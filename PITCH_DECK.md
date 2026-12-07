# Amber Computer — 9-Slide Pitch Deck Outline (Track 01: AGI)

## Slide 1: Title
- **Amber Computer: Long-Horizon AGI for Construction Procurement**
- Track 01 (Amber General Intelligence) — Covering 1.1, 1.2, and 1.3
- Kaya AI India Hackathon Edition 2 | [Your Team Name & College/Company]

## Slide 2: The $5.18M Problem on Data Center Builds
- Buying a 480V switchgear package or chasing late MEP submittals is not one chat prompt — it spans weeks, dozens of messy files, and $185k/day critical path risk.
- One missed exclusion (Aluminum busbar, omitted seismic cert) or one late switchboard costs millions.

## Slide 3: Introducing Amber Computer
- Give Amber any plain-English construction job -> compiles a durable DAG, dispatches 4 specialist sub-agents, catches cross-specialist disagreements, and pauses before irreversible actions.
- Native **MCP Server** (`stdio` + HTTP JSON-RPC 2.0) so Kaya's Amber can plug into it directly.

## Slide 4: Architecture — Beyond an API Wrapper
- **SQLite Durable State Machine**: Checkpoints every step + `idempotency_keys` ledger (at-most-once execution for emails & POs).
- **4 Specialist Sub-Agents**: `bid_leveler`, `spec_compliance`, `schedule_risk`, `submittal_chaser`.
- **Conflict Adjudicator + Human Safety Gates**: Never auto-sends emails or POs >$500k.

## Slide 5: Catching Real Procurement Traps (1.2 Conductor)
- **VoltMax**: Looks $175k cheaper ($1.545M) -> Bid Leveler uncovers +$413k hidden exclusions ($1.958M) + Spec Auditor disqualifies Aluminum busbar & series rating.
- **Eaton**: 100% spec compliant ($1.765M) -> Schedule Risk flags 28-day critical path breach ($5.18M exposure).
- **Winner**: Siemens ($1.720M, 8/8 spec pass, 14-day schedule cushion).

## Slide 6: Multi-Day Resilience & Crash Recovery (1.3)
- Day +3 live disruptions: Late Trane reply updates `submittal_log.csv` & cancels stale chase email; Arjun Kapoor OOO auto-delegates PO gate to Ananya Sen per `MSG-901`; +$65k copper surcharge re-levels automatically.
- Cold-restart recovery proves **0 duplicate emails, 0 duplicate POs**.

## Slide 7: Trustworthiness & Anti-Hallucination
- Every finding links to clickable line-level citations (`specs/div26_480v_switchgear_spec.md:L14`, `bids/switchgear_bids.json`, `mailbox/inbox.json`).
- Calibrated confidence scores + honest gap detection when asked about missing documents (e.g. geotechnical reports).

## Slide 8: Performance, Cost & Production Readiness
- Pluggable Claude 3.5 Sonnet / GPT-4o-mini + offline deterministic engine.
- **~90ms & $0.003/run** (offline/hybrid) or **~1.8s & $0.012/run** (live LLM).
- 5/5 automated `pytest` integration tests passing; 2-command local setup.

## Slide 9: Live Demo & Next Steps for Round 2
- Live walkthrough: Switchgear Award -> Day +3 Disruption -> Crash Recovery -> MCP JSON-RPC call.
- Round 2 vision: Live ERP/Procore/Primavera P6 connectors + multi-package portfolio optimization.
