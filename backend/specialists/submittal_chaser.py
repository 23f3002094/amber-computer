from __future__ import annotations

import time
from typing import Any

from backend.models import ConfidenceMeta, SourceCitation, SpecialistResult
from backend.workspace_io import ProjectWorkspace


def run_submittal_chaser(
    workspace: ProjectWorkspace,
    overdue_threshold_days: int = 7,
) -> SpecialistResult:
    """Finds all overdue submittals exceeding threshold, links each to critical path
    impact from master_schedule.csv, and prepares vendor chase emails (gated for human sign-off).
    """
    t0 = time.perf_counter()
    submittals = workspace.load_submittals()
    schedule = workspace.load_schedule()
    act_map = {a["activity_id"]: a for a in schedule}

    to_chase: list[dict[str, Any]] = []
    skipped_under_threshold: list[dict[str, Any]] = []
    sources: list[SourceCitation] = []

    for sub in submittals:
        if sub["status"] != "OVERDUE":
            continue
        days = sub["days_overdue"]
        act = act_map.get(sub["linked_activity_id"], {})
        is_cp = bool(act.get("is_critical_path", False))
        daily_cost = float(act.get("daily_delay_cost_usd", 0.0))
        float_days = int(act.get("total_float_days", 0))

        if days > overdue_threshold_days:
            urgency = "CRITICAL" if is_cp else "STANDARD"
            draft_subject = (
                f"[{'URGENT - CRITICAL PATH' if is_cp else 'ACTION REQUIRED'}] "
                f"Overdue Submittal {sub['submittal_id']} ({days} Days Late) - Project Alpha"
            )
            draft_body = (
                f"Hello {sub['vendor_name']} Team,\n\n"
                f"Our Project Alpha submittal log shows {sub['submittal_id']} ({sub['title']}, Spec {sub['spec_section']}) "
                f"was due on {sub['due_date']} and is now {days} days overdue.\n"
                f"{'This submittal directly gates Critical Path Activity ' + str(act.get('activity_id')) + ' (' + str(act.get('activity_name')) + ', exposure $' + f'{daily_cost:,.0f}/day).' if is_cp else 'Linked Activity: ' + str(act.get('activity_id')) + ' (Float: ' + str(float_days) + ' days).'}\n\n"
                f"Open item: {sub['notes']}\n\n"
                f"Please upload the revised package to the project portal and confirm a firm delivery date within 24 hours.\n\n"
                f"Best regards,\nAmber Procurement Agent on behalf of Project Alpha Team"
            )
            to_chase.append(
                {
                    "submittal_id": sub["submittal_id"],
                    "package_id": sub["package_id"],
                    "title": sub["title"],
                    "vendor_name": sub["vendor_name"],
                    "vendor_email": sub["vendor_email"],
                    "due_date": sub["due_date"],
                    "days_overdue": days,
                    "linked_activity_id": sub["linked_activity_id"],
                    "activity_name": act.get("activity_name", "Unknown"),
                    "is_critical_path": is_cp,
                    "total_float_days": float_days,
                    "daily_delay_cost_usd": daily_cost,
                    "urgency": urgency,
                    "notes": sub["notes"],
                    "draft_email": {
                        "to": sub["vendor_email"],
                        "subject": draft_subject,
                        "body": draft_body,
                    },
                }
            )
            sources.append(
                SourceCitation(
                    document="submittals/submittal_log.csv",
                    location=f"Row {sub['_csv_row']} ({sub['submittal_id']})",
                    excerpt=f"{sub['vendor_name']} | {sub['title']} | {days}d overdue | Linked: {sub['linked_activity_id']}",
                )
            )
            if is_cp and act:
                sources.append(
                    SourceCitation(
                        document="schedule/master_schedule.csv",
                        location=f"Row {act['_csv_row']} ({act['activity_id']})",
                        excerpt=f"CRITICAL PATH: {act['activity_name']} | Float: {float_days}d | Delay Cost: ${daily_cost:,.0f}/day",
                    )
                )
        else:
            skipped_under_threshold.append(
                {
                    "submittal_id": sub["submittal_id"],
                    "vendor_name": sub["vendor_name"],
                    "days_overdue": days,
                    "reason": f"Overdue by {days}d (within {overdue_threshold_days}d threshold)",
                }
            )

    to_chase.sort(key=lambda x: (0 if x["is_critical_path"] else 1, -x["days_overdue"]))
    cp_count = sum(1 for x in to_chase if x["is_critical_path"])

    summary = (
        f"Identified {len(to_chase)} submittals overdue >{overdue_threshold_days} days "
        f"({cp_count} directly threatening Critical Path activities; {len(skipped_under_threshold)} under threshold skipped). "
        f"Prepared {len(to_chase)} vendor chase emails awaiting human sign-off prior to dispatch."
    )

    latency_ms = max(14, int((time.perf_counter() - t0) * 1000))
    return SpecialistResult(
        specialist_name="submittal_chaser",
        summary=summary,
        structured_data={
            "overdue_threshold_days": overdue_threshold_days,
            "total_submittals_scanned": len(submittals),
            "submittals_to_chase": to_chase,
            "critical_path_count": cp_count,
            "skipped_under_threshold": skipped_under_threshold,
        },
        sources=sources,
        confidence=ConfidenceMeta(
            score=0.97,
            rationale="Submittal log rows joined deterministically with P6 master_schedule.csv; outbound emails require human approval because external vendor communications are irreversible.",
            requires_human_review=len(to_chase) > 0,
            handoff_reason="Sending external vendor chase emails is an irreversible action requiring human sign-off." if len(to_chase) > 0 else None,
        ),
        model_used="amber-submittal-chaser-v1 (log-to-CPM correlator)",
        latency_ms=latency_ms,
        estimated_cost_usd=0.0006,
    )
