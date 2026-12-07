from __future__ import annotations

import re
from typing import Any, Optional

from backend.models import PlanStep, SourceCitation
from backend.workspace_io import ProjectWorkspace


def classify_and_extract(prompt: str, preset_id: Optional[str] = None) -> dict[str, Any]:
    p = prompt.lower()
    budget_override: Optional[float] = None
    m_budget = re.search(r"\$\s*([\d,.]+)\s*(m|million|k)?", p)
    if m_budget:
        val = float(m_budget.group(1).replace(",", ""))
        unit = m_budget.group(2)
        if unit in ("m", "million"):
            val *= 1_000_000
        elif unit == "k":
            val *= 1_000
        if val >= 100_000:
            budget_override = val

    threshold_days = 7
    m_days = re.search(r"(\d+)\s*(day|days)", p)
    if m_days:
        threshold_days = int(m_days.group(1))
    elif "two week" in p or "2 week" in p:
        threshold_days = 14

    m_date = re.search(r"(202\d-\d{2}-\d{2})", prompt)
    need_by_override = m_date.group(1) if m_date else None

    wants_submittals = any(k in p for k in ("submittal", "chase", "overdue", "late"))
    wants_switchgear = any(
        k in p for k in ("switchgear", "480", "bid", "order", "award", "vendor", "procure", "spec", "package")
    )
    wants_schedule = any(k in p for k in ("schedule", "risk", "critical path", "delay", "float", "timeline"))

    if preset_id == "late_submittals":
        job_type = "submittal_chase"
    elif preset_id == "switchgear_award":
        job_type = "switchgear_procurement"
    elif preset_id == "multiday_ops":
        job_type = "long_horizon_recovery"
    elif wants_switchgear and wants_submittals:
        job_type = "full_project_orchestration"
    elif wants_switchgear:
        job_type = "switchgear_procurement"
    elif wants_submittals:
        job_type = "submittal_chase"
    elif wants_schedule:
        job_type = "schedule_risk_audit"
    else:
        job_type = "general_unexpected_job"

    return {
        "job_type": job_type,
        "budget_override": budget_override,
        "threshold_days": threshold_days,
        "need_by_override": need_by_override,
        "wants_submittals": wants_submittals or job_type in ("submittal_chase", "full_project_orchestration", "long_horizon_recovery"),
        "wants_switchgear": wants_switchgear or job_type in ("switchgear_procurement", "full_project_orchestration", "long_horizon_recovery"),
    }


def build_plan(job_id: str, intent: dict[str, Any]) -> list[PlanStep]:
    steps: list[PlanStep] = []
    order = 1

    def add(key: str, title: str, desc: str, specialist: str, irreversible: bool = False) -> None:
        nonlocal order
        steps.append(
            PlanStep(
                step_id=f"STEP-{order:02d}",
                order=order,
                title=title,
                description=desc,
                specialist=specialist,
                irreversible=irreversible,
                idempotency_key=f"{job_id}:{key}",
            )
        )
        order += 1

    add(
        "context_gather",
        "Gather Project Context & Governance Policies",
        "Scan mailbox, approval delegation rules, budget caps, and workspace files to detect constraints and missing records.",
        "context_gatherer",
    )
    if intent["wants_switchgear"]:
        add("bid_leveling", "Dispatch Bid Leveling Specialist", "Normalize vendor quotes onto a common scope, detect hidden exclusions, and calculate leveled TCO.", "bid_leveler")
        add("spec_compliance", "Dispatch Spec & Submittal Compliance Specialist", "Audit vendor technical datasheets line-by-line against CSI Division 26 24 13 specification.", "spec_compliance")
        add("schedule_risk", "Dispatch Schedule & Delivery Risk Specialist", "Cross-check vendor delivery commitments and lead times against P6 critical path activities.", "schedule_risk")
        add("adjudicate_conflicts", "Cross-Check Specialists & Adjudicate Disagreements", "Reconcile raw price vs leveled TCO, technical disqualifiers, and critical path float erosion.", "adjudicator")
        add("gate_po_award", "Prepare PO Release Gate (Human Sign-Off Required)", "Stage irreversible Purchase Order commitment above $500k approval threshold with full evidence bundle.", "executor", irreversible=True)

    if intent["wants_submittals"]:
        add("submittal_audit", f"Dispatch Submittal Chaser Specialist (>{intent['threshold_days']}d Overdue)", "Identify overdue submittals, map each to critical path delay cost, and draft vendor chase emails.", "submittal_chaser")
        if not intent["wants_switchgear"]:
            add("schedule_risk", "Dispatch Schedule & Delivery Risk Specialist", "Quantify schedule float erosion and daily delay cost exposure across overdue packages.", "schedule_risk")
        add("gate_chase_emails", "Prepare Outbound Vendor Chase Emails (Human Sign-Off Required)", "Stage irreversible vendor escalation emails with per-vendor idempotency keys so no vendor is ever emailed twice.", "executor", irreversible=True)

    if not intent["wants_switchgear"] and not intent["wants_submittals"]:
        add("schedule_risk", "Audit Project Schedule & Delivery Exposure", "Cross-reference active packages, bids, and submittals against critical path schedule.", "schedule_risk")
        add("general_synthesis", "Synthesize Evidence-Backed Answer & Flag Data Gaps", "Answer the novel request strictly from verified workspace records; flag missing documents instead of guessing.", "adjudicator")

    return steps


def gather_context(workspace: ProjectWorkspace, prompt: str) -> dict[str, Any]:
    docs = workspace.list_documents()
    mailbox = workspace.load_mailbox()
    sources: list[SourceCitation] = []
    for msg in mailbox:
        if any(w in msg["body"].lower() or w in msg["subject"].lower() for w in ("delegate", "approval", "urgent", "slot")):
            sources.append(
                SourceCitation(
                    document="mailbox/inbox.json",
                    location=f"Email {msg['email_id']} ({msg['date'][:10]})",
                    excerpt=f"{msg['subject']}: {msg['body'][:160]}",
                )
            )

    missing_signals: list[str] = []
    p_lower = prompt.lower()
    for topic, hint in [
        ("geotechnical", "No geotechnical / soil boring report exists in Project Alpha workspace."),
        ("concrete", "No concrete mix design or structural rebar bid package exists in workspace."),
        ("permit", "Municipal building permits are not stored in the current project folder."),
        ("insurance", "Vendor COI / insurance certificates are not attached in workspace."),
        ("transformer", "Medium-voltage transformer bids are not yet uploaded (only 480V switchgear PKG-EL-480V-01 is present)."),
    ]:
        if topic in p_lower:
            missing_signals.append(hint)

    return {
        "documents_indexed": len(docs),
        "mailbox_messages_scanned": len(mailbox),
        "governance_policy": {
            "po_approval_threshold_usd": 500000.0,
            "primary_approver": "Arjun Kapoor (Project Director)",
            "leave_delegate": "Ananya Sen (VP Commercial)",
            "leave_window": "2026-12-09 to 2026-12-11",
        },
        "missing_context_gaps": missing_signals,
        "sources": sources,
    }
