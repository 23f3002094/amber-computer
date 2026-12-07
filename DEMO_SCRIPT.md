# 5-Minute Demo Video Script — Amber Computer (Track 01)

- **0:00–0:35 | Hook**: Open Mission Control (`http://localhost:5173`). State Track 01 (1.1 + 1.2 + 1.3): *"Amber Computer is a durable, long-horizon procurement agent with a native MCP server."*
- **0:35–1:45 | 1.2 Conductor & Conflict Catching**: Click **1.2 480V Switchgear Award** (with P6 503 failure toggle ON). Show:
  1. Automatic recovery from transient P6 503 failure.
  2. Two Cross-Specialist Conflicts caught: VoltMax low-bid trap (+$413k exclusions + Aluminum busbar) and Eaton 28-day critical path breach ($5.18M risk).
  3. Click any citation chip to open the real CSI spec / datasheet line-by-line in the Source Drawer.
- **1:45–2:55 | 1.3 Multi-Day Disruption & Human Gate**: Click **Advance +3 Days**. Show:
  1. Trane's late reply updates `submittal_log.csv`.
  2. Arjun Kapoor OOO auto-delegates the PO gate to **Ananya Sen** (citing `MSG-901`).
  3. Siemens +$65k copper surcharge re-levels to $1.785M (still $65k under cap).
  4. Open **Approval Queue**, click **Approve & Commit** to issue the PO.
- **2:55–3:45 | Crash Recovery & Zero Duplicates**: Click **Crash & Recover**. Show the green banner: *Checkpoint restored, idempotent steps skipped, 0 duplicate emails, 0 duplicate POs*.
- **3:45–4:25 | 1.1 Anti-Hallucination & Submittals**: Click **Unexpected Job (Missing Docs)** to show Amber refusing to hallucinate geotechnical/insurance data and lowering confidence for human handoff.
- **4:25–5:00 | Native MCP Server**: Open **MCP & Audit Lab**, click `tools/list` and `tools/call: bid_leveler` to show live structured JSON-RPC 2.0 responses ready for Kaya's Amber.
