from __future__ import annotations

import shutil
from pathlib import Path

from fastapi.testclient import TestClient

from backend.api import app
from backend.mcp_server import AmberMCPHandler
from backend.store import DurableStore
from backend.workspace_io import ProjectWorkspace

client = TestClient(app)


def test_health_and_reset():
    r = client.post("/api/demo/reset")
    assert r.status_code == 200
    h = client.get("/api/health").json()
    assert h["status"] == "ok"
    assert h["mcp_tools_count"] >= 6


def test_switchgear_orchestration_catches_conflicts_and_gates_po():
    client.post("/api/demo/reset")
    resp = client.post(
        "/api/jobs",
        json={
            "preset_id": "switchgear_award",
            "prompt": "Order 480V switchgear package by 2027-03-15 within $1,850,000 budget.",
            "inject_transient_failure": True,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    job = data["job"]

    assert job["status"] == "waiting_approval"
    assert job["telemetry"]["recoveries_completed"] >= 1
    assert len(job["conflicts"]) == 2

    # Bid leveler must catch VoltMax low-bid trap and pick Siemens
    bid_data = job["specialist_results"]["bid_leveler"]["structured_data"]
    assert bid_data["bid_trap_detected"] is True
    assert bid_data["raw_lowest_vendor"] == "VoltMax Power Systems Pvt. Ltd."
    assert bid_data["leveled_winner_vendor"] == "Siemens Energy India Ltd."
    assert bid_data["leveled_winner_tco_usd"] == 1720000.0

    # Spec compliance must disqualify VoltMax and cite both documents
    spec_data = job["specialist_results"]["spec_compliance"]["structured_data"]
    assert "Siemens Energy India Ltd." in spec_data["compliant_vendors"]
    assert "VoltMax Power Systems Pvt. Ltd." not in spec_data["compliant_vendors"]
    assert len(job["specialist_results"]["spec_compliance"]["sources"]) >= 4

    # Must NOT have issued PO before human approval
    assert len(data["issued_pos"]) == 0
    assert len(job["approvals"]) == 1
    apr_id = job["approvals"][0]["approval_id"]

    # Simulate Day +3 disruption (Arjun OOO -> Ananya Sen + $65k copper surcharge)
    ev_resp = client.post(
        f"/api/jobs/{job['job_id']}/simulate-event",
        json={"scenario": "day_3_disruption"},
    )
    assert ev_resp.status_code == 200
    ev_job = ev_resp.json()["job"]
    assert ev_job["sim_day"] == 4
    assert "Ananya Sen" in ev_job["approvals"][0]["approver_name"]
    assert ev_job["approvals"][0]["financial_impact_usd"] == 1785000.0

    # Approve PO
    ap_resp = client.post(
        f"/api/jobs/{job['job_id']}/approvals/{apr_id}",
        json={"decision": "approve", "reviewer": "Ananya Sen (VP Commercial)"},
    )
    assert ap_resp.status_code == 200
    assert len(ap_resp.json()["issued_pos"]) == 1

    # Duplicate approval attempt MUST NOT issue a second PO
    dup_resp = client.post(
        f"/api/jobs/{job['job_id']}/approvals/{apr_id}",
        json={"decision": "approve", "reviewer": "Ananya Sen (VP Commercial)"},
    )
    assert len(dup_resp.json()["issued_pos"]) == 1
    assert dup_resp.json()["job"]["telemetry"]["idempotent_skips"] >= 1

    # Crash & recover must report zero duplicates
    rec = client.post(f"/api/jobs/{job['job_id']}/simulate-crash-recover").json()
    assert rec["recovered"] is True
    assert rec["duplicate_emails_sent"] == 0
    assert rec["duplicate_pos_issued"] == 0


def test_late_submittals_chaser_and_idempotency():
    client.post("/api/demo/reset")
    resp = client.post(
        "/api/jobs",
        json={
            "preset_id": "late_submittals",
            "prompt": "Chase every submittal more than 7 days late and tell me which threaten critical path.",
        },
    )
    assert resp.status_code == 200
    job = resp.json()["job"]
    sub_data = job["specialist_results"]["submittal_chaser"]["structured_data"]
    assert len(sub_data["submittals_to_chase"]) == 4  # SUB-001, SUB-002, SUB-003, SUB-006 (SUB-004 is 4d)
    assert sub_data["critical_path_count"] == 3
    assert len(job["approvals"]) == 4

    # Approve first email
    first_apr = job["approvals"][0]["approval_id"]
    r2 = client.post(
        f"/api/jobs/{job['job_id']}/approvals/{first_apr}",
        json={"decision": "approve", "reviewer": "Priya Deshmukh"},
    )
    assert len(r2.json()["sent_emails"]) == 1


def test_unexpected_job_flags_missing_data_honestly():
    client.post("/api/demo/reset")
    resp = client.post(
        "/api/jobs",
        json={
            "prompt": "Audit our geotechnical soil boring report and insurance certificates for transformer yard.",
        },
    )
    assert resp.status_code == 200
    job = resp.json()["job"]
    assert job["overall_confidence"]["requires_human_review"] is True
    assert job["overall_confidence"]["score"] < 0.85


def test_mcp_jsonrpc_protocol():
    client.post("/api/demo/reset")
    init = client.post("/api/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "initialize"}).json()
    assert init["result"]["serverInfo"]["name"] == "amber-computer-mcp"

    tools = client.post("/api/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"}).json()
    tool_names = [t["name"] for t in tools["result"]["tools"]]
    assert "amber_run_job" in tool_names
    assert "specialist_bid_leveler" in tool_names

    call = client.post(
        "/api/mcp",
        json={
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "specialist_bid_leveler", "arguments": {}},
        },
    ).json()
    assert call["result"]["isError"] is False
    assert call["result"]["structuredContent"]["structured_data"]["leveled_winner_vendor"] == "Siemens Energy India Ltd."
