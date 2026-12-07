from __future__ import annotations

import uuid
from typing import Any, Optional

from backend.adjudicator import adjudicate_switchgear, short_id
from backend.llm_client import llm_client
from backend.models import (
    ApprovalRequest,
    ApprovalStatus,
    AuditLogEntry,
    ConfidenceMeta,
    JobRecord,
    JobStatus,
    PlanStep,
    SourceCitation,
    StepStatus,
    TelemetrySummary,
)
from backend.planner import build_plan, classify_and_extract, gather_context
from backend.sim_events import apply_multiday_event, recover_after_crash
from backend.specialists.bid_leveler import run_bid_leveler
from backend.specialists.schedule_risk import run_schedule_risk
from backend.specialists.spec_compliance import run_spec_compliance
from backend.specialists.submittal_chaser import run_submittal_chaser
from backend.store import DurableStore, utc_now_iso
from backend.workspace_io import ProjectWorkspace


class AmberConductor:
    """Track 01: Amber Computer (AGI) -- Long-horizon generalist orchestrator."""

    def __init__(self, store: DurableStore, workspace: ProjectWorkspace) -> None:
        self.store = store
        self.workspace = workspace

    def _audit(
        self,
        job: JobRecord,
        actor: str,
        action: str,
        detail: str,
        idem_key: Optional[str] = None,
        deduplicated: bool = False,
    ) -> None:
        self.store.append_audit(
            AuditLogEntry(
                log_id=short_id("LOG"),
                job_id=job.job_id,
                timestamp=utc_now_iso(),
                sim_day=job.sim_day,
                actor=actor,
                action=action,
                detail=detail,
                idempotency_key=idem_key,
                deduplicated=deduplicated,
            )
        )

    def create_and_run_job(
        self,
        prompt: str,
        preset_id: Optional[str] = None,
        inject_transient_failure: bool = False,
    ) -> JobRecord:
        job_id = short_id("JOB")
        now = utc_now_iso()
        intent = classify_and_extract(prompt, preset_id=preset_id)
        job = JobRecord(
            job_id=job_id,
            prompt=prompt,
            job_type=intent["job_type"],
            status=JobStatus.PLANNING,
            sim_day=1,
            sim_date="2026-12-07",
            created_at=now,
            updated_at=now,
            plan=build_plan(job_id, intent),
            telemetry=TelemetrySummary(primary_model=llm_client.model_name, llm_mode=llm_client.mode),
        )
        self.store.save_job(job)
        self._audit(
            job,
            "amber_conductor",
            "JOB_CREATED",
            f"Classified job as '{intent['job_type']}' and compiled {len(job.plan)}-step durable execution plan.",
        )
        return self.execute_pending_steps(
            job_id,
            intent_overrides=intent,
            inject_transient_failure=inject_transient_failure,
        )

    def execute_pending_steps(
        self,
        job_id: str,
        intent_overrides: Optional[dict[str, Any]] = None,
        inject_transient_failure: bool = False,
        price_adjustments: Optional[dict[str, float]] = None,
    ) -> JobRecord:
        job = self.store.get_job(job_id)
        if not job:
            raise ValueError(f"Job not found: {job_id}")

        intent = intent_overrides or classify_and_extract(job.prompt)
        job.status = JobStatus.RUNNING
        self.store.save_job(job)

        context_data: dict[str, Any] = {}
        adjudication_decision: dict[str, Any] = {}

        for step in job.plan:
            if step.status in (StepStatus.COMPLETED, StepStatus.SKIPPED_IDEMPOTENT):
                continue

            existing = self.store.has_idempotency_key(step.idempotency_key)
            if existing and step.status != StepStatus.WAITING_APPROVAL:
                step.status = StepStatus.SKIPPED_IDEMPOTENT
                step.output = existing["result"]
                job.telemetry.idempotent_skips += 1
                self._audit(
                    job,
                    "idempotency_guard",
                    "STEP_SKIPPED_IDEMPOTENT",
                    f"Step {step.step_id} already committed; skipped to prevent duplicate execution.",
                    idem_key=step.idempotency_key,
                    deduplicated=True,
                )
                self.store.save_job(job)
                continue

            step.status = StepStatus.RUNNING
            step.started_at = utc_now_iso()
            self.store.save_job(job)

            if inject_transient_failure and step.specialist == "schedule_risk" and step.retry_count == 0:
                step.retry_count = 1
                step.error = "Transient P6 Primavera API timeout (503) -- recovered automatically on retry #1"
                job.telemetry.recoveries_completed += 1
                step.status = StepStatus.FAILED_RECOVERED
                self._audit(
                    job,
                    "amber_conductor",
                    "TOOL_FAILURE_RETRY",
                    f"Step {step.step_id} hit transient tool failure (503). Saved checkpoint and recovered on retry #1.",
                )
                self.store.save_job(job)

            if step.specialist == "context_gatherer":
                ctx = gather_context(self.workspace, job.prompt)
                context_data = ctx
                has_gaps = len(ctx["missing_context_gaps"]) > 0
                step.output = {k: v for k, v in ctx.items() if k != "sources"}
                step.sources = ctx["sources"]
                step.confidence = ConfidenceMeta(
                    score=0.62 if has_gaps else 0.96,
                    rationale=(
                        "Detected missing source documents in workspace; flagged gaps instead of fabricating data."
                        if has_gaps
                        else "All governance policies, budget caps, and project documents indexed from workspace."
                    ),
                    requires_human_review=has_gaps,
                    handoff_reason="; ".join(ctx["missing_context_gaps"]) if has_gaps else None,
                )
                step.status = StepStatus.COMPLETED
                step.completed_at = utc_now_iso()
                self.store.record_idempotency_key(step.idempotency_key, job.job_id, step.specialist, step.output)
                self._audit(
                    job,
                    "context_gatherer",
                    "CONTEXT_INDEXED",
                    f"Indexed {ctx['documents_indexed']} workspace files & {ctx['mailbox_messages_scanned']} emails.",
                    idem_key=step.idempotency_key,
                )

            elif step.specialist in ("bid_leveler", "spec_compliance", "schedule_risk", "submittal_chaser"):
                if step.specialist == "bid_leveler":
                    res = run_bid_leveler(
                        self.workspace,
                        budget_override_usd=intent.get("budget_override"),
                        price_adjustments=price_adjustments,
                    )
                elif step.specialist == "spec_compliance":
                    res = run_spec_compliance(self.workspace)
                elif step.specialist == "schedule_risk":
                    res = run_schedule_risk(self.workspace, target_need_by=intent.get("need_by_override"))
                else:
                    res = run_submittal_chaser(
                        self.workspace, overdue_threshold_days=int(intent.get("threshold_days", 7))
                    )

                job.specialist_results[step.specialist] = res
                job.telemetry.specialist_calls += 1
                job.telemetry.total_latency_ms += res.latency_ms
                job.telemetry.total_estimated_cost_usd = round(
                    job.telemetry.total_estimated_cost_usd + res.estimated_cost_usd, 5
                )
                step.output = {"summary": res.summary, **res.structured_data}
                step.sources = res.sources
                step.confidence = res.confidence
                step.status = StepStatus.COMPLETED
                step.completed_at = utc_now_iso()
                self.store.record_idempotency_key(
                    step.idempotency_key, job.job_id, step.specialist, {"summary": res.summary}
                )
                self._audit(job, step.specialist, "SPECIALIST_COMPLETE", res.summary, idem_key=step.idempotency_key)

            elif step.specialist == "adjudicator":
                adjudication_decision = self._run_adjudicator_step(job, step, context_data)

            elif step.specialist == "executor":
                created = self._stage_approvals(job, step, adjudication_decision)
                step.status = StepStatus.WAITING_APPROVAL
                step.output = {
                    "staged_approvals": len(created),
                    "approval_ids": [a.approval_id for a in created],
                    "message": "Paused at human-in-the-loop safety gate.",
                }
                self._audit(
                    job,
                    "safety_gate",
                    "APPROVAL_REQUIRED",
                    f"Paused before irreversible step '{step.title}'. Staged {len(created)} approval request(s).",
                )

            self.store.save_job(job)

        self._finalize_report(job)
        return self.store.save_job(job)

    def _run_adjudicator_step(
        self, job: JobRecord, step: PlanStep, context_data: dict[str, Any]
    ) -> dict[str, Any]:
        if all(k in job.specialist_results for k in ("bid_leveler", "spec_compliance", "schedule_risk")):
            conflicts, decision = adjudicate_switchgear(
                job.specialist_results["bid_leveler"].structured_data,
                job.specialist_results["spec_compliance"].structured_data,
                job.specialist_results["schedule_risk"].structured_data,
            )
            job.conflicts = conflicts
            step.output = {"conflicts_detected": len(conflicts), "decision": decision}
            step.sources = [s for c in conflicts for s in c.sources]
            step.confidence = ConfidenceMeta(
                score=0.95 if not decision.get("requires_escalation") else 0.58,
                rationale=(
                    f"Resolved {len(conflicts)} cross-specialist conflicts; {decision.get('recommended_vendor')} uniquely satisfies budget, CSI spec, and critical path."
                    if not decision.get("requires_escalation")
                    else decision.get("escalation_reason", "Human escalation required.")
                ),
                requires_human_review=True,
                handoff_reason="Award value exceeds $500,000 PO governance limit (MSG-901); requires Arjun Kapoor sign-off.",
            )
            step.status = StepStatus.COMPLETED
            step.completed_at = utc_now_iso()
            self.store.record_idempotency_key(step.idempotency_key, job.job_id, step.specialist, step.output)
            self._audit(
                job,
                "conflict_adjudicator",
                "CONFLICTS_ADJUDICATED",
                f"Caught {len(conflicts)} specialist disagreements. Recommended award: {decision.get('recommended_vendor')}.",
                idem_key=step.idempotency_key,
            )
            return decision

        gaps = context_data.get("missing_context_gaps", [])
        sched = job.specialist_results.get("schedule_risk")
        fallback_ans = (
            f"Analyzed Project Alpha records for custom request: '{job.prompt}'. "
            + (
                f"Missing source data detected ({'; '.join(gaps)}) -- Amber refuses to guess and hands off to human engineer. "
                if gaps
                else "Grounded strictly in Project Alpha master schedule, specs, bids, and mailbox. "
            )
            + (sched.summary if sched else "")
        )
        synth = llm_client.synthesize_brief(
            system_prompt="You are Amber Computer, a grounded construction procurement agent. Only cite supplied facts.",
            user_prompt=f"User job: {job.prompt}\nKnown facts: {fallback_ans}",
            fallback_text=fallback_ans,
        )
        job.telemetry.primary_model = synth["model"]
        job.telemetry.llm_mode = synth["mode"]
        job.telemetry.total_latency_ms += synth["latency_ms"]
        job.telemetry.total_estimated_cost_usd = round(
            job.telemetry.total_estimated_cost_usd + synth["estimated_cost_usd"], 5
        )
        step.output = {
            "response": synth["text"],
            "missing_data_gaps": gaps,
            "grounded_records_checked": context_data.get("documents_indexed", 0),
        }
        step.sources = sched.sources if sched else []
        step.confidence = ConfidenceMeta(
            score=0.52 if gaps else 0.89,
            rationale=(
                "Incomplete workspace documents for requested domain; escalated to human instead of fabricating facts."
                if gaps
                else "Synthesized directly from Project Alpha structured files."
            ),
            requires_human_review=bool(gaps),
            handoff_reason="; ".join(gaps) if gaps else None,
        )
        step.status = StepStatus.COMPLETED
        step.completed_at = utc_now_iso()
        self.store.record_idempotency_key(step.idempotency_key, job.job_id, step.specialist, step.output)
        self._audit(job, "amber_conductor", "GENERAL_SYNTHESIS", synth["text"][:220], idem_key=step.idempotency_key)
        return {}

    def _stage_approvals(
        self, job: JobRecord, step: PlanStep, adjudication_decision: dict[str, Any]
    ) -> list[ApprovalRequest]:
        created: list[ApprovalRequest] = []
        if "gate_po_award" in step.idempotency_key:
            dec = adjudication_decision
            if not dec and "bid_leveler" in job.specialist_results:
                _, dec = adjudicate_switchgear(
                    job.specialist_results["bid_leveler"].structured_data,
                    job.specialist_results["spec_compliance"].structured_data,
                    job.specialist_results["schedule_risk"].structured_data,
                )
            if dec and dec.get("recommended_vendor"):
                po_idem = f"{job.job_id}:PO:{dec['bid_id']}"
                if not any(a.idempotency_key == po_idem for a in job.approvals):
                    req = ApprovalRequest(
                        approval_id=short_id("APR"),
                        job_id=job.job_id,
                        step_id=step.step_id,
                        action_type="RELEASE_PO",
                        irreversible=True,
                        idempotency_key=po_idem,
                        title=f"Release Purchase Order: {dec['recommended_vendor']} (${dec['award_amount_usd']:,.0f})",
                        recipient_or_target=f"{dec['recommended_vendor']} ({dec['vendor_email']})",
                        financial_impact_usd=float(dec["award_amount_usd"]),
                        approver_name="Arjun Kapoor",
                        approver_role="Project Director",
                        payload={
                            "package_id": "PKG-EL-480V-01",
                            "vendor_name": dec["recommended_vendor"],
                            "bid_id": dec["bid_id"],
                            "amount_usd": dec["award_amount_usd"],
                            "projected_delivery_date": dec["projected_delivery_date"],
                            "schedule_buffer_days": dec["schedule_buffer_days"],
                            "spec_compliance_pct": dec["spec_compliance_pct"],
                            "budget_savings_usd": dec["budget_savings_usd"],
                            "payment_terms": "20% advance, 60% FWT pass, 20% commissioning",
                        },
                        rationale=(
                            f"Unique vendor passing all 3 specialists: 100% CSI 26 24 13 compliant, "
                            f"${dec['budget_savings_usd']:,.0f} under budget, and delivers {dec['schedule_buffer_days']} days ahead of Critical Path A-2040. "
                            f"Requires written sign-off per MSG-901 (>$500k cap)."
                        ),
                        sources=[
                            SourceCitation(
                                document="mailbox/inbox.json",
                                location="Email MSG-901",
                                excerpt="Any PO over $500,000 or vendor commitment requires my written approval before release.",
                            ),
                            SourceCitation(
                                document="bids/switchgear_bids.json",
                                location=dec["bid_id"],
                                excerpt=f"Firm quote ${dec['award_amount_usd']:,.0f}, delivery {dec['projected_delivery_date']}",
                            ),
                        ],
                        confidence=ConfidenceMeta(
                            score=0.95,
                            rationale="High analytical confidence; held strictly because issuing a binding $1.72M PO is irreversible.",
                            requires_human_review=True,
                            handoff_reason="Irreversible financial commitment > $500,000",
                        ),
                        created_at=utc_now_iso(),
                    )
                    job.approvals.append(req)
                    created.append(req)

        elif "gate_chase_emails" in step.idempotency_key:
            sub_res = job.specialist_results.get("submittal_chaser")
            if sub_res:
                for item in sub_res.structured_data.get("submittals_to_chase", []):
                    em_idem = f"{job.job_id}:EMAIL:{item['submittal_id']}:{item['vendor_email']}"
                    if not any(a.idempotency_key == em_idem for a in job.approvals):
                        req = ApprovalRequest(
                            approval_id=short_id("APR"),
                            job_id=job.job_id,
                            step_id=step.step_id,
                            action_type="SEND_EMAIL",
                            irreversible=True,
                            idempotency_key=em_idem,
                            title=f"Chase {item['submittal_id']} ({item['days_overdue']}d late) -- {item['vendor_name']}",
                            recipient_or_target=item["vendor_email"],
                            financial_impact_usd=float(item["daily_delay_cost_usd"]),
                            approver_name="Priya Deshmukh",
                            approver_role="Electrical & Submittals Lead",
                            payload={
                                "submittal_id": item["submittal_id"],
                                "vendor_name": item["vendor_name"],
                                "to": item["draft_email"]["to"],
                                "subject": item["draft_email"]["subject"],
                                "body": item["draft_email"]["body"],
                                "is_critical_path": item["is_critical_path"],
                                "daily_delay_cost_usd": item["daily_delay_cost_usd"],
                            },
                            rationale=(
                                f"{item['submittal_id']} is {item['days_overdue']} days overdue and links to {item['linked_activity_id']} "
                                f"({'CRITICAL PATH $' + format(int(item['daily_delay_cost_usd']), ',') + '/day' if item['is_critical_path'] else 'Float ' + str(item['total_float_days']) + 'd'})."
                            ),
                            sources=[
                                SourceCitation(
                                    document="submittals/submittal_log.csv",
                                    location=item["submittal_id"],
                                    excerpt=f"{item['vendor_name']} | {item['title']} | {item['days_overdue']}d overdue",
                                )
                            ],
                            confidence=ConfidenceMeta(
                                score=0.97,
                                rationale="Verified overdue against submittal log and P6 schedule; paused before sending external email.",
                                requires_human_review=True,
                                handoff_reason="External vendor email cannot be unsent once dispatched.",
                            ),
                            created_at=utc_now_iso(),
                        )
                        job.approvals.append(req)
                        created.append(req)
        return created

    def _finalize_report(self, job: JobRecord) -> None:
        pending = [a for a in job.approvals if a.status == ApprovalStatus.PENDING]
        approved = sum(1 for a in job.approvals if a.status == ApprovalStatus.APPROVED)
        job.status = JobStatus.WAITING_APPROVAL if pending else JobStatus.COMPLETED

        bullets = [
            job.specialist_results[k].summary
            for k in ("bid_leveler", "spec_compliance", "schedule_risk", "submittal_chaser")
            if k in job.specialist_results
        ]
        fallback_exec = " ".join(bullets) if bullets else "Completed analysis of Project Alpha workspace."
        synth = llm_client.synthesize_brief(
            system_prompt="You are Amber Computer, Kaya AI's construction procurement agent. Write a crisp 3-sentence executive briefing using ONLY supplied facts.",
            user_prompt=f"Job: {job.prompt}\nFacts:\n" + "\n".join(f"- {b}" for b in bullets),
            fallback_text=fallback_exec,
            max_tokens=220,
        )
        job.telemetry.primary_model = synth["model"]
        job.telemetry.llm_mode = synth["mode"]
        job.telemetry.total_latency_ms += synth["latency_ms"]
        job.telemetry.total_estimated_cost_usd = round(
            job.telemetry.total_estimated_cost_usd + synth["estimated_cost_usd"], 5
        )

        step_scores = [s.confidence.score for s in job.plan if s.confidence is not None]
        avg_conf = round(sum(step_scores) / len(step_scores), 3) if step_scores else 0.90
        needs_human = bool(pending) or any(s.confidence and s.confidence.requires_human_review for s in job.plan)
        job.overall_confidence = ConfidenceMeta(
            score=avg_conf,
            rationale=f"Aggregated across {len(step_scores)} verified specialist/audit steps with full source citations.",
            requires_human_review=needs_human,
            handoff_reason=f"{len(pending)} irreversible action(s) awaiting human approval." if pending else None,
        )
        job.final_report = {
            "executive_summary": synth["text"],
            "job_status": job.status.value,
            "sim_day": job.sim_day,
            "sim_date": job.sim_date,
            "conflicts_caught": len(job.conflicts),
            "pending_approvals": len(pending),
            "committed_actions": approved,
            "sent_emails_count": len(self.store.list_sent_emails(job.job_id)),
            "issued_pos_count": len(self.store.list_issued_pos(job.job_id)),
            "key_findings": bullets,
        }

    def decide_approval(
        self, job_id: str, approval_id: str, decision: str, reviewer: str, note: str = ""
    ) -> JobRecord:
        job = self.store.get_job(job_id)
        if not job:
            raise ValueError(f"Job not found: {job_id}")
        target = next((a for a in job.approvals if a.approval_id == approval_id), None)
        if not target:
            raise ValueError(f"Approval not found: {approval_id}")

        if target.status != ApprovalStatus.PENDING:
            self._audit(
                job,
                "idempotency_guard",
                "DUPLICATE_APPROVAL_IGNORED",
                f"Approval {approval_id} already finalized as {target.status.value}; blocked duplicate execution.",
                idem_key=target.idempotency_key,
                deduplicated=True,
            )
            job.telemetry.idempotent_skips += 1
            return self.store.save_job(job)

        target.decided_at = utc_now_iso()
        target.decision_note = note or f"{decision.title()}d by {reviewer}"

        if decision == "reject":
            target.status = ApprovalStatus.REJECTED
            self._audit(
                job,
                reviewer,
                "ACTION_REJECTED",
                f"Rejected {target.action_type}: {target.title}. Note: {target.decision_note}",
                idem_key=target.idempotency_key,
            )
        else:
            target.status = ApprovalStatus.APPROVED
            if self.store.has_idempotency_key(target.idempotency_key):
                job.telemetry.idempotent_skips += 1
                self._audit(
                    job,
                    "idempotency_guard",
                    "SIDE_EFFECT_DEDUPLICATED",
                    f"Blocked duplicate {target.action_type} for key {target.idempotency_key}.",
                    idem_key=target.idempotency_key,
                    deduplicated=True,
                )
            elif target.action_type == "SEND_EMAIL":
                comm_id = short_id("MAIL")
                self.store.record_sent_email(
                    comm_id,
                    job.job_id,
                    target.idempotency_key,
                    target.payload["to"],
                    target.payload["subject"],
                    target.payload["body"],
                    reviewer,
                )
                self.store.record_idempotency_key(
                    target.idempotency_key, job.job_id, "SEND_EMAIL", {"comm_id": comm_id, "to": target.payload["to"]}
                )
                self._audit(
                    job,
                    "amber_executor",
                    "EMAIL_SENT",
                    f"Dispatched {comm_id} to {target.payload['to']} (Approved by {reviewer}).",
                    idem_key=target.idempotency_key,
                )
            elif target.action_type == "RELEASE_PO":
                po_num = f"PO-ALPHA-{uuid.uuid4().hex[:5].upper()}"
                self.store.record_issued_po(
                    po_num,
                    job.job_id,
                    target.idempotency_key,
                    target.payload["vendor_name"],
                    target.payload["package_id"],
                    float(target.payload["amount_usd"]),
                    target.payload["projected_delivery_date"],
                    reviewer,
                )
                self.store.record_idempotency_key(
                    target.idempotency_key,
                    job.job_id,
                    "RELEASE_PO",
                    {"po_number": po_num, "vendor": target.payload["vendor_name"]},
                )
                self._audit(
                    job,
                    "amber_executor",
                    "PO_ISSUED",
                    f"Issued {po_num} to {target.payload['vendor_name']} for ${target.payload['amount_usd']:,.0f} (Approved by {reviewer}).",
                    idem_key=target.idempotency_key,
                )

        step_approvals = [a for a in job.approvals if a.step_id == target.step_id]
        if all(a.status != ApprovalStatus.PENDING for a in step_approvals):
            for s in job.plan:
                if s.step_id == target.step_id:
                    s.status = StepStatus.COMPLETED
                    s.completed_at = utc_now_iso()

        self._finalize_report(job)
        return self.store.save_job(job)

    def simulate_multiday_event(self, job_id: str, scenario: str = "day_3_disruption") -> JobRecord:
        job = self.store.get_job(job_id)
        if not job:
            raise ValueError(f"Job not found: {job_id}")
        apply_multiday_event(self.store, self.workspace, job, scenario, self._audit)
        self._finalize_report(job)
        return self.store.save_job(job)

    def simulate_crash_and_recover(self, job_id: str) -> dict[str, Any]:
        return recover_after_crash(self.store, job_id, self._audit)
