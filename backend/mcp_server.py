from __future__ import annotations

import json
import sys
from typing import Any

from backend.conductor import AmberConductor
from backend.specialists.bid_leveler import run_bid_leveler
from backend.specialists.schedule_risk import run_schedule_risk
from backend.specialists.spec_compliance import run_spec_compliance
from backend.specialists.submittal_chaser import run_submittal_chaser
from backend.store import DurableStore
from backend.workspace_io import ProjectWorkspace

PROTOCOL_VERSION = "2024-11-05"

MCP_TOOLS = [
    {
        "name": "amber_run_job",
        "description": "Execute any plain-English construction procurement or project engineering job end-to-end with durable SQLite state, specialist orchestration, conflict detection, and human approval gates.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "description": "Plain-English construction job instruction"},
                "inject_transient_failure": {"type": "boolean", "default": False},
            },
            "required": ["prompt"],
        },
    },
    {
        "name": "specialist_bid_leveler",
        "description": "Normalize vendor bids onto a common scope, uncover hidden exclusions with dollar plug estimates, and rank by leveled TCO with source citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "budget_override_usd": {"type": "number", "description": "Optional budget cap override in USD"}
            },
        },
    },
    {
        "name": "specialist_spec_compliance",
        "description": "Audit vendor technical datasheets line-by-line against CSI Division 26 24 13 specification with dual-document line citations.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "specialist_schedule_risk",
        "description": "Evaluate vendor delivery dates and overdue submittals against the P6 critical path schedule to compute float erosion and $/day delay risk.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "target_need_by": {"type": "string", "description": "Optional ISO need-by date (YYYY-MM-DD)"}
            },
        },
    },
    {
        "name": "specialist_submittal_chaser",
        "description": "Find all overdue submittals above a threshold, rank by critical path impact, and prepare vendor chase emails.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "overdue_threshold_days": {"type": "integer", "default": 7}
            },
        },
    },
    {
        "name": "amber_get_job_state",
        "description": "Retrieve the durable checkpointed state, specialist results, conflicts, and audit log of an existing Amber job.",
        "inputSchema": {
            "type": "object",
            "properties": {"job_id": {"type": "string"}},
            "required": ["job_id"],
        },
    },
]


class AmberMCPHandler:
    """Standard JSON-RPC 2.0 MCP Server implementation usable over stdio or HTTP."""

    def __init__(self, store: DurableStore, workspace: ProjectWorkspace) -> None:
        self.store = store
        self.workspace = workspace
        self.conductor = AmberConductor(store, workspace)

    def handle_request(self, req: dict[str, Any]) -> dict[str, Any]:
        req_id = req.get("id")
        method = req.get("method", "")
        params = req.get("params") or {}

        try:
            if method == "initialize":
                result = {
                    "protocolVersion": PROTOCOL_VERSION,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {
                        "name": "amber-computer-mcp",
                        "version": "1.0.0",
                        "description": "Kaya AI Hackathon Track 01 - Amber General Intelligence MCP Server",
                    },
                }
            elif method == "tools/list":
                result = {"tools": MCP_TOOLS}
            elif method == "tools/call":
                name = params.get("name", "")
                args = params.get("arguments") or {}
                structured = self._dispatch_tool(name, args)
                result = {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(structured, indent=2),
                        }
                    ],
                    "structuredContent": structured,
                    "isError": False,
                }
            elif method == "ping":
                result = {"status": "ok"}
            else:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32601, "message": f"Method not found: {method}"},
                }

            return {"jsonrpc": "2.0", "id": req_id, "result": result}
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32000, "message": str(exc)},
            }

    def _dispatch_tool(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        if name == "amber_run_job":
            job = self.conductor.create_and_run_job(
                prompt=args["prompt"],
                inject_transient_failure=bool(args.get("inject_transient_failure", False)),
            )
            return job.model_dump()
        if name == "specialist_bid_leveler":
            res = run_bid_leveler(
                self.workspace, budget_override_usd=args.get("budget_override_usd")
            )
            return res.model_dump()
        if name == "specialist_spec_compliance":
            return run_spec_compliance(self.workspace).model_dump()
        if name == "specialist_schedule_risk":
            return run_schedule_risk(
                self.workspace, target_need_by=args.get("target_need_by")
            ).model_dump()
        if name == "specialist_submittal_chaser":
            return run_submittal_chaser(
                self.workspace,
                overdue_threshold_days=int(args.get("overdue_threshold_days", 7)),
            ).model_dump()
        if name == "amber_get_job_state":
            job = self.store.get_job(args["job_id"])
            if not job:
                raise ValueError(f"Job not found: {args['job_id']}")
            return {
                "job": job.model_dump(),
                "audit_logs": [a.model_dump() for a in self.store.get_audit_logs(job.job_id)],
            }
        raise ValueError(f"Unknown MCP tool: {name}")


def run_stdio_server() -> None:
    """Entry point for stdio MCP clients (e.g. Kaya Amber, Claude Desktop)."""
    store = DurableStore()
    workspace = ProjectWorkspace()
    handler = AmberMCPHandler(store, workspace)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = handler.handle_request(req)
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    run_stdio_server()
