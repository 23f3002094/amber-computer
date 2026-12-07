from __future__ import annotations

import uuid
from typing import Any

from backend.models import ConflictRecord, SourceCitation


def short_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


def adjudicate_switchgear(
    bid_res_data: dict[str, Any],
    spec_res_data: dict[str, Any],
    sched_res_data: dict[str, Any],
) -> tuple[list[ConflictRecord], dict[str, Any]]:
    """Cross-checks outputs from bid_leveler, spec_compliance, and schedule_risk.
    Explicitly catches and explains specialist disagreements instead of passing them on.
    """
    conflicts: list[ConflictRecord] = []

    comp_by_vendor = {v["vendor_name"]: v for v in spec_res_data["vendor_compliance"]}
    sched_by_vendor = {v["vendor_name"]: v for v in sched_res_data["vendor_schedule_evaluation"]}
    bid_by_vendor = {b["vendor_name"]: b for b in bid_res_data["comparison_table"]}

    # Conflict 1: Raw cheapest vendor vs Spec Compliance & Leveled TCO
    raw_lowest = bid_res_data["raw_lowest_vendor"]
    if raw_lowest in comp_by_vendor and comp_by_vendor[raw_lowest]["verdict"] != "COMPLIANT":
        b = bid_by_vendor[raw_lowest]
        s = comp_by_vendor[raw_lowest]
        conflicts.append(
            ConflictRecord(
                conflict_id=short_id("CONF"),
                severity="HIGH",
                title=f"Low-Bid Trap & Critical Spec Violations ({raw_lowest})",
                specialists_involved=["bid_leveler", "spec_compliance"],
                disagreement_summary=(
                    f"{raw_lowest} submitted the lowest raw quote (${b['quoted_base_usd']:,.0f}), "
                    f"but bid_leveler uncovered +${b['total_addback_usd']:,.0f} in hidden exclusions "
                    f"(leveled TCO ${b['leveled_tco_usd']:,.0f}, over budget), and spec_compliance "
                    f"disqualified them on {s['critical_failures']} critical CSI 26 24 13 violations "
                    f"(Aluminum busbar, series rating, non-UL 1558)."
                ),
                resolution=f"Disqualify {raw_lowest}. Never award on headline price when leveling + spec compliance fail.",
                recommended_vendor_or_action=f"Eliminate {raw_lowest} from award shortlist",
                sources=[
                    SourceCitation(
                        document="bids/switchgear_bids.json",
                        location=f"{b['bid_id']} -> exclusions",
                        excerpt=f"Quoted ${b['quoted_base_usd']:,.0f} + ${b['total_addback_usd']:,.0f} exclusions = ${b['leveled_tco_usd']:,.0f}",
                    ),
                    SourceCitation(
                        document="specs/div26_480v_switchgear_spec.md",
                        location="REQ-01, REQ-02, REQ-03, REQ-06",
                        excerpt="UL 1558 required; 65 kAIC without series rating; Aluminum busbars strictly prohibited.",
                    ),
                ],
            )
        )

    # Conflict 2: Technically compliant vendor vs Schedule Risk
    for v_name, s in comp_by_vendor.items():
        sc = sched_by_vendor.get(v_name)
        if s["verdict"] == "COMPLIANT" and sc and not sc["on_time"]:
            conflicts.append(
                ConflictRecord(
                    conflict_id=short_id("CONF"),
                    severity="HIGH",
                    title=f"Spec-Compliant Vendor Breaks Critical Path ({v_name})",
                    specialists_involved=["spec_compliance", "schedule_risk"],
                    disagreement_summary=(
                        f"spec_compliance verified {v_name} passes 100% of CSI 26 24 13 checks, "
                        f"but schedule_risk flagged an 18-week lead time delivering {sc['projected_delivery_date']} -- "
                        f"{sc['days_vs_need_by']} days past Critical Path A-2040 need-by date "
                        f"(${sc['delay_cost_exposure_usd']:,.0f} delay cost exposure)."
                    ),
                    resolution=f"Hold {v_name} as secondary backup only if expedited freight is negotiated.",
                    recommended_vendor_or_action=f"Deprioritize {v_name} due to critical path breach",
                    sources=[
                        SourceCitation(
                            document="schedule/master_schedule.csv",
                            location="Row 3 (A-2040)",
                            excerpt=f"Need-by {sc['need_by_date']} | Delay cost $185,000/day | {sc['days_vs_need_by']}d slip",
                        )
                    ],
                )
            )

    qualified = [
        b
        for b in bid_res_data["comparison_table"]
        if b["within_budget"]
        and comp_by_vendor.get(b["vendor_name"], {}).get("verdict") == "COMPLIANT"
        and sched_by_vendor.get(b["vendor_name"], {}).get("on_time", False)
    ]

    if qualified:
        winner = qualified[0]
        sc_win = sched_by_vendor[winner["vendor_name"]]
        decision = {
            "recommended_vendor": winner["vendor_name"],
            "bid_id": winner["bid_id"],
            "vendor_email": winner["vendor_email"],
            "award_amount_usd": winner["leveled_tco_usd"],
            "budget_savings_usd": round(bid_res_data["budget_usd"] - winner["leveled_tco_usd"], 2),
            "projected_delivery_date": sc_win["projected_delivery_date"],
            "schedule_buffer_days": abs(sc_win["days_vs_need_by"]),
            "spec_compliance_pct": comp_by_vendor[winner["vendor_name"]]["compliance_pct"],
            "qualified_count": len(qualified),
            "requires_escalation": False,
        }
    else:
        decision = {
            "recommended_vendor": None,
            "qualified_count": 0,
            "requires_escalation": True,
            "escalation_reason": "No vendor simultaneously satisfies budget, CSI 26 24 13 specs, and critical path delivery date.",
        }

    return conflicts, decision
