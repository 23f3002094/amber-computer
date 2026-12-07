from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from backend.conductor import AmberConductor
from backend.llm_client import llm_client
from backend.mcp_server import AmberMCPHandler, MCP_TOOLS
from backend.models import ApprovalDecisionRequest, CreateJobRequest, SimulateEventRequest
from backend.specialists.bid_leveler import run_bid_leveler
from backend.specialists.schedule_risk import run_schedule_risk
from backend.specialists.spec_compliance import run_spec_compliance
from backend.specialists.submittal_chaser import run_submittal_chaser
from backend.store import DurableStore
from backend.workspace_io import ProjectWorkspace

# Keep pristine backup copy of Project Alpha seed files so demo reset restores clean state
SEED_BACKUP = Path("data/_project_alpha_seed")
LIVE_WORKSPACE = Path("data/project_alpha")
if not SEED_BACKUP.exists() and LIVE_WORKSPACE.exists():
    shutil.copytree(LIVE_WORKSPACE, SEED_BACKUP)

store = DurableStore("data/amber_state.db")
workspace = ProjectWorkspace(LIVE_WORKSPACE)
conductor = AmberConductor(store, workspace)
mcp_handler = AmberMCPHandler(store, workspace)

app = FastAPI(
    title="Amber Computer -- Track 01 AGI Procurement Platform",
    version="1.0.0",
    description="Long-horizon construction procurement agent with specialist orchestration, durable SQLite recovery, human approval gates, and native MCP server.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

PRESET_SCENARIOS = [
    {
        "id": "switchgear_award",
        "track_ref": "1.2 The Conductor",
        "label": "480V Switchgear Award",
        "prompt": "Get the 480V switchgear package (PKG-EL-480V-01) for Project Alpha ordered by 2027-03-15 within our $1,850,000 budget. Level all vendor bids, check datasheets against CSI 26 24 13, verify critical path schedule risk, resolve any specialist disagreements, and stage the PO for approval.",
        "inject_transient_failure": True,
    },
    {
        "id": "late_submittals",
        "track_ref": "1.1 Any Job End-to-End",
        "label": "Chase Late Submittals (>7d)",
        "prompt": "Chase every submittal more than 7 days late, map each one to the P6 critical path schedule to show daily delay cost exposure, draft vendor escalation emails for sign-off, and report which ones put Project Alpha handover at risk.",
        "inject_transient_failure": False,
    },
    {
        "id": "multiday_ops",
        "track_ref": "1.3 Multi-Day & Recovery",
        "label": "Full Package + Submittals Ops",
        "prompt": "Run full Project Alpha critical procurement sweep: order the 480V switchgear package by 2027-03-15 under $1.85M AND chase all submittals more than 7 days overdue, protecting critical path milestones and holding all irreversible actions for sign-off.",
        "inject_transient_failure": True,
    },
    {
        "id": "unexpected_gap",
        "track_ref": "Anti-Hallucination Test",
        "label": "Unexpected Job (Missing Docs)",
        "prompt": "Review our geotechnical soil boring report and vendor insurance certificates for the medium-voltage transformer yard before Friday.",
        "inject_transient_failure": False,
    },
]


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "amber-computer",
        "llm_mode": llm_client.mode,
        "primary_model": llm_client.model_name,
        "mcp_tools_count": len(MCP_TOOLS),
        "jobs_persisted": len(store.list_jobs()),
    }


@app.get("/api/presets")
def get_presets() -> dict[str, Any]:
    return {"presets": PRESET_SCENARIOS}


@app.get("/api/jobs")
def list_jobs() -> dict[str, Any]:
    return {
        "jobs": [j.model_dump() for j in store.list_jobs()],
        "sent_emails": store.list_sent_emails(),
        "issued_pos": store.list_issued_pos(),
    }


@app.post("/api/jobs")
def create_job(req: CreateJobRequest) -> dict[str, Any]:
    job = conductor.create_and_run_job(
        prompt=req.prompt,
        preset_id=req.preset_id,
        inject_transient_failure=req.inject_transient_failure,
    )
    return {
        "job": job.model_dump(),
        "audit_logs": [a.model_dump() for a in store.get_audit_logs(job.job_id)],
        "sent_emails": store.list_sent_emails(job.job_id),
        "issued_pos": store.list_issued_pos(job.job_id),
    }


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str) -> dict[str, Any]:
    job = store.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return {
        "job": job.model_dump(),
        "audit_logs": [a.model_dump() for a in store.get_audit_logs(job_id)],
        "sent_emails": store.list_sent_emails(job_id),
        "issued_pos": store.list_issued_pos(job_id),
    }


@app.post("/api/jobs/{job_id}/approvals/{approval_id}")
def decide_approval(job_id: str, approval_id: str, req: ApprovalDecisionRequest) -> dict[str, Any]:
    try:
        job = conductor.decide_approval(
            job_id=job_id,
            approval_id=approval_id,
            decision=req.decision,
            reviewer=req.reviewer,
            note=req.note,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return {
        "job": job.model_dump(),
        "audit_logs": [a.model_dump() for a in store.get_audit_logs(job_id)],
        "sent_emails": store.list_sent_emails(job_id),
        "issued_pos": store.list_issued_pos(job_id),
    }


@app.post("/api/jobs/{job_id}/simulate-event")
def simulate_event(job_id: str, req: SimulateEventRequest) -> dict[str, Any]:
    try:
        job = conductor.simulate_multiday_event(job_id=job_id, scenario=req.scenario)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return {
        "job": job.model_dump(),
        "audit_logs": [a.model_dump() for a in store.get_audit_logs(job_id)],
        "sent_emails": store.list_sent_emails(job_id),
        "issued_pos": store.list_issued_pos(job_id),
    }


@app.post("/api/jobs/{job_id}/simulate-crash-recover")
def simulate_crash_recover(job_id: str) -> dict[str, Any]:
    try:
        result = conductor.simulate_crash_and_recover(job_id=job_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    result["job"] = result["job"].model_dump()
    result["audit_logs"] = [a.model_dump() for a in store.get_audit_logs(job_id)]
    result["sent_emails"] = store.list_sent_emails(job_id)
    result["issued_pos"] = store.list_issued_pos(job_id)
    return result


@app.get("/api/workspace/documents")
def list_documents() -> dict[str, Any]:
    return {
        "project": "Project Alpha - 40MW Hyperscale Data Center (Navi Mumbai)",
        "documents": workspace.list_documents(),
        "submittals": workspace.load_submittals(),
        "schedule": workspace.load_schedule(),
        "mailbox": workspace.load_mailbox(),
    }


@app.get("/api/workspace/document")
def read_document(path: str) -> dict[str, Any]:
    try:
        return workspace.get_document_preview(path)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.post("/api/specialists/{specialist_name}")
def call_specialist_direct(specialist_name: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    args = body or {}
    if specialist_name == "bid_leveler":
        return run_bid_leveler(workspace, budget_override_usd=args.get("budget_override_usd")).model_dump()
    if specialist_name == "spec_compliance":
        return run_spec_compliance(workspace).model_dump()
    if specialist_name == "schedule_risk":
        return run_schedule_risk(workspace, target_need_by=args.get("target_need_by")).model_dump()
    if specialist_name == "submittal_chaser":
        return run_submittal_chaser(
            workspace, overdue_threshold_days=int(args.get("overdue_threshold_days", 7))
        ).model_dump()
    raise HTTPException(status_code=404, detail=f"Unknown specialist: {specialist_name}")


@app.post("/api/mcp")
def mcp_http_endpoint(payload: dict[str, Any]) -> dict[str, Any]:
    return mcp_handler.handle_request(payload)


@app.post("/api/demo/reset")
def reset_demo() -> dict[str, Any]:
    store.reset_all()
    if SEED_BACKUP.exists():
        shutil.copytree(SEED_BACKUP, LIVE_WORKSPACE, dirs_exist_ok=True)
    return {"reset": True, "message": "Durable SQLite state and Project Alpha workspace restored to Day 1 seed."}


# Serve built React frontend in production (single-URL deploy)
FRONTEND_DIST = Path("frontend/dist")
if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")
