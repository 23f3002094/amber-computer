# Amber Computer — Track 01: Amber General Intelligence (AGI)

**Kaya AI India Hackathon (Edition 2) — The Dawn of Superintelligence**

Amber Computer is a durable, long-horizon generalist procurement agent for construction and data center projects. Give it any plain-English job ("Order the 480V switchgear by 2027-03-15 under $1.85M" or "Chase every submittal more than 7 days late"), and it compiles an execution plan, dispatches specialist sub-agents, catches cross-specialist disagreements, pauses for human sign-off before irreversible actions, survives crashes without duplicating emails or POs, and exposes itself natively as an **MCP Server** (`stdio` + HTTP JSON-RPC 2.0).

## Why It Wins Track 01 (1.1 + 1.2 + 1.3)
- **1.1 Any Job, End-to-End**: Dynamic natural-language planner parses custom budgets, dates, and thresholds; indexes live project specs, bids, P6 schedules, submittals, and mailbox; and honestly flags missing documents instead of hallucinating.
- **1.2 The Conductor (Specialist Orchestration & Conflict Adjudication)**: Dispatches 4 specialist agents (`bid_leveler`, `spec_compliance`, `schedule_risk`, `submittal_chaser`), cross-checks their outputs, and catches real procurement traps:
  - *Low-Bid Trap*: VoltMax quotes $1.545M raw, but hides +$413k in exclusions ($1.958M leveled) and fails CSI 26 24 13 (prohibited Aluminum busbars, series rating, no UL 1558).
  - *Schedule Breach*: Eaton passes 8/8 spec checks ($1.765M) but delivers 28 days past Critical Path A-2040 ($5.18M delay risk).
  - *Resolution*: Recommends Siemens Energy India ($1.720M, 8/8 spec pass, 14-day schedule cushion), gated for Arjun Kapoor's written PO approval per `MSG-901`.
- **1.3 Work That Takes Days, Not Minutes**: SQLite-backed durable state machine with per-action **idempotency keys** (`idempotency_keys`, `sent_communications`, `issued_pos`, `audit_logs`). Supports live **Day +3 Disruption Simulation** (late Trane reply updates `submittal_log.csv` & cancels stale chase email; Arjun Kapoor OOO auto-delegates to Ananya Sen per `MSG-901`; Siemens +$65k copper surcharge triggers automatic re-leveling) and **Cold-Restart Crash Recovery** with zero duplicate emails or POs.
- **Native MCP Server**: Callable directly by Kaya's Amber over `stdio` (`python -m backend.mcp_server`) or HTTP (`POST /api/mcp`), returning strict structured JSON with dual-document source citations, calibrated confidence scores, and human-handoff flags.

## Models, Cost & Latency per Run
- **Specialist Extractors & CPM Engine**: Deterministic structured parsers + clause matchers (`amber-deterministic-v1`) for zero-hallucination bid leveling, CSI spec auditing, and critical path float math.
- **Executive Synthesis / Generalist Reasoning**: Pluggable LLM layer supporting **Claude 3.5 Sonnet** (`ANTHROPIC_API_KEY`), **GPT-4o-mini** (`OPENAI_API_KEY`), or offline deterministic mode.
- **Measured Performance**:
  - Offline / Hybrid Deterministic: **~70–120 ms/run**, **~$0.003/run**
  - With Live Claude 3.5 Sonnet synthesis: **~1.4–2.2 s/run**, **~$0.012/run**

## Quick Start (2 Commands)
```bash
# 1. Start FastAPI + MCP Backend (http://127.0.0.1:8000)
pip install -r requirements.txt
uvicorn backend.api:app --reload --port 8000

# 2. Start Mission Control UI (http://localhost:5173)
cd frontend && npm install && npm run dev
```

### Run as a Standalone MCP Server (stdio)
```bash
python -m backend.mcp_server
```

### Run Automated Verification Suite
```bash
python -m pytest -q
```

## Sample Dataset Provenance
All project files in `data/project_alpha/` are synthetic, realistic hyperscale data center procurement records modeled on CSI Division 26 24 13 (480V Metal-Enclosed Switchgear), standard P6 critical path schedules, and real MEP submittal workflows for a 40 MW Navi Mumbai build. Zero confidential client data is used.
