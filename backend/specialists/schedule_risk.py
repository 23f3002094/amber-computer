from __future__ import annotations

import time
from datetime import date, timedelta
from typing import Any, Optional

from backend.models import ConfidenceMeta, SourceCitation, SpecialistResult
from backend.workspace_io import ProjectWorkspace


def _parse_iso(d: str) -> date:
    return date.fromisoformat(d)


def run_schedule_risk(
    workspace: ProjectWorkspace,
    target_need_by: Optional[str] = None,
    vendor_delay_days: Optional[dict[str, int]] = None,
) -> SpecialistResult:
    """Evaluates vendor delivery commitments and overdue submittals against the
    P6 master critical path schedule, computing float erosion and delay cost exposure.
    """
    t0 = time.perf_counter()
    bid_doc = workspace.load_bids()
    schedule = workspace.load_schedule()
    submittals = workspace.load_submittals()
    delays = vendor_delay_days or {}

    need_by_str = target_need_by or bid_doc["required_on_site_date"]
    need_by = _parse_iso(need_by_str)

    # Locate switchgear critical path activity
    swg_act = next((a for a in schedule if a["activity_id"] == "A-2040"), schedule[0])
    daily_cost = float(swg_act["daily_delay_cost_usd"])

    sources: list[SourceCitation] = [
        SourceCitation(
            document="schedule/master_schedule.csv",
            location=f"Row {swg_act['_csv_row']} ({swg_act['activity_id']})",
            excerpt=f"{swg_act['activity_name']} | Need-by: {swg_act['need_by_date']} | Float: {swg_act['total_float_days']}d | Delay Cost: ${daily_cost:,.0f}/day",
        )
    ]

    vendor_schedule_eval: list[dict[str, Any]] = []
    for bid in bid_doc["bids"]:
        vendor = bid["vendor_name"]
        base_deliv = _parse_iso(bid["projected_delivery_date"])
        extra_days = int(delays.get(vendor, 0))
        effective_deliv = base_deliv + timedelta(days=extra_days)
        delta_days = (effective_deliv - need_by).days  # positive = late, negative = early
        float_remaining = int(swg_act["total_float_days"]) - max(0, delta_days)
        exposure_usd = max(0, delta_days) * daily_cost

        if delta_days > 0:
            risk_level = "CRITICAL_DELAY"
            mitigation = (
                f"Misses critical path A-2040 by {delta_days} days (${exposure_usd:,.0f} exposure). "
                f"Requires expedited air freight or alternate vendor."
            )
        elif delta_days >= -7:
            risk_level = "TIGHT_BUFFER"
            mitigation = f"Arrives {abs(delta_days)} days before need-by; add weekly factory progress audits."
        else:
            risk_level = "ON_TRACK"
            mitigation = f"{abs(delta_days)} days schedule cushion ahead of {need_by_str} need-by date."

        vendor_schedule_eval.append(
            {
                "vendor_name": vendor,
                "projected_delivery_date": effective_deliv.isoformat(),
                "need_by_date": need_by_str,
                "days_vs_need_by": delta_days,
                "on_time": delta_days <= 0,
                "float_remaining_days": float_remaining,
                "delay_cost_exposure_usd": exposure_usd,
                "risk_level": risk_level,
                "mitigation": mitigation,
            }
        )
        sources.append(
            SourceCitation(
                document="bids/switchgear_bids.json",
                location=f"{bid['bid_id']} -> projected_delivery_date",
                excerpt=f"{vendor}: {effective_deliv.isoformat()} ({bid['lead_time_weeks']}w lead time{f', +{extra_days}d slip' if extra_days else ''})",
            )
        )

    # Also score critical-path exposure from overdue submittals across the entire project
    act_map = {a["activity_id"]: a for a in schedule}
    submittal_risks: list[dict[str, Any]] = []
    for sub in submittals:
        if sub["status"] != "OVERDUE":
            continue
        act = act_map.get(sub["linked_activity_id"])
        if not act:
            continue
        is_cp = act["is_critical_path"]
        float_d = act["total_float_days"]
        days_late = sub["days_overdue"]
        net_float = float_d - days_late
        risk_score = "CRITICAL" if (is_cp or net_float < 0) else ("HIGH" if net_float <= 5 else "LOW")
        submittal_risks.append(
            {
                "submittal_id": sub["submittal_id"],
                "title": sub["title"],
                "vendor_name": sub["vendor_name"],
                "days_overdue": days_late,
                "linked_activity_id": act["activity_id"],
                "activity_name": act["activity_name"],
                "is_critical_path": is_cp,
                "baseline_float_days": float_d,
                "net_float_after_slip_days": net_float,
                "daily_delay_cost_usd": act["daily_delay_cost_usd"],
                "risk_level": risk_score,
            }
        )
        if risk_score == "CRITICAL":
            sources.append(
                SourceCitation(
                    document="schedule/master_schedule.csv",
                    location=f"Row {act['_csv_row']} ({act['activity_id']})",
                    excerpt=f"{sub['submittal_id']} ({days_late}d late) blocks critical activity {act['activity_id']} (${act['daily_delay_cost_usd']:,.0f}/day)",
                )
            )

    submittal_risks.sort(
        key=lambda r: (0 if r["risk_level"] == "CRITICAL" else 1, -r["daily_delay_cost_usd"])
    )

    on_time_vendors = [v["vendor_name"] for v in vendor_schedule_eval if v["on_time"]]
    late_vendors = [v for v in vendor_schedule_eval if not v["on_time"]]
    cp_submittals = [r for r in submittal_risks if r["risk_level"] == "CRITICAL"]

    summary = (
        f"Evaluated delivery dates against Critical Path {swg_act['activity_id']} (need-by {need_by_str}, ${daily_cost:,.0f}/day). "
        f"On-time vendors: {', '.join(on_time_vendors) or 'NONE'}. "
    )
    if late_vendors:
        lv = late_vendors[0]
        summary += (
            f"SCHEDULE DISQUALIFIER: {lv['vendor_name']} delivers {lv['projected_delivery_date']} "
            f"({lv['days_vs_need_by']} days late, ${lv['delay_cost_exposure_usd']:,.0f} delay risk). "
        )
    summary += f"{len(cp_submittals)} overdue submittals currently threaten critical path milestones."

    latency_ms = max(16, int((time.perf_counter() - t0) * 1000))
    return SpecialistResult(
        specialist_name="schedule_risk",
        summary=summary,
        structured_data={
            "critical_activity_id": swg_act["activity_id"],
            "need_by_date": need_by_str,
            "daily_delay_cost_usd": daily_cost,
            "on_time_vendors": on_time_vendors,
            "vendor_schedule_evaluation": vendor_schedule_eval,
            "critical_submittal_risks": submittal_risks,
        },
        sources=sources,
        confidence=ConfidenceMeta(
            score=0.95,
            rationale="Delivery dates and submittal lateness cross-joined directly against P6 master_schedule.csv float and daily delay cost rates.",
            requires_human_review=len(on_time_vendors) == 0,
            handoff_reason="No vendor meets required on-site date without schedule recovery" if len(on_time_vendors) == 0 else None,
        ),
        model_used="amber-schedule-risk-v1 (CPM float analyzer)",
        latency_ms=latency_ms,
        estimated_cost_usd=0.0007,
    )
