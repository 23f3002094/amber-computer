from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

WORKSPACE_ROOT = Path("data/project_alpha")


class ProjectWorkspace:
    """Structured accessor for Project Alpha files (specs, bids, submittals, schedule, mailbox).
    Every specialist reads live files from disk so Amber never relies on hardcoded answers.
    """

    def __init__(self, root: Path = WORKSPACE_ROOT) -> None:
        self.root = Path(root)

    def read_text_with_lines(self, rel_path: str) -> tuple[str, list[str]]:
        full = self.root / rel_path
        text = full.read_text(encoding="utf-8-sig")
        return text, text.splitlines()

    def load_bids(self) -> dict[str, Any]:
        return json.loads((self.root / "bids/switchgear_bids.json").read_text(encoding="utf-8-sig"))

    def load_submittals(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        with (self.root / "submittals/submittal_log.csv").open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for idx, row in enumerate(reader, start=2):
                row["_csv_row"] = idx
                row["days_overdue"] = int(row["days_overdue"] or 0)
                rows.append(row)
        return rows

    def update_submittal_status(
        self, submittal_id: str, new_status: str, received_date: str = "", note_append: str = ""
    ) -> dict[str, Any] | None:
        path = self.root / "submittals/submittal_log.csv"
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            fieldnames = list(reader.fieldnames or [])
            rows = list(reader)

        updated = None
        for row in rows:
            if row["submittal_id"] == submittal_id:
                row["status"] = new_status
                if received_date:
                    row["received_date"] = received_date
                    row["days_overdue"] = "0"
                if note_append:
                    row["notes"] = f"{row['notes']} | {note_append}".strip(" |")
                updated = dict(row)
                break

        if updated:
            with path.open("w", encoding="utf-8-sig", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)
        return updated

    def load_schedule(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        with (self.root / "schedule/master_schedule.csv").open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for idx, row in enumerate(reader, start=2):
                row["_csv_row"] = idx
                row["total_float_days"] = int(row["total_float_days"] or 0)
                row["daily_delay_cost_usd"] = float(row["daily_delay_cost_usd"] or 0)
                row["is_critical_path"] = str(row["is_critical_path"]).lower() == "true"
                rows.append(row)
        return rows

    def load_mailbox(self) -> list[dict[str, Any]]:
        return json.loads((self.root / "mailbox/inbox.json").read_text(encoding="utf-8-sig"))

    def append_mailbox_message(self, msg: dict[str, Any]) -> None:
        path = self.root / "mailbox/inbox.json"
        messages = self.load_mailbox()
        if not any(m["email_id"] == msg["email_id"] for m in messages):
            messages.append(msg)
            path.write_text(json.dumps(messages, indent=2), encoding="utf-8-sig")

    def list_documents(self) -> list[dict[str, Any]]:
        docs: list[dict[str, Any]] = []
        for p in sorted(self.root.rglob("*")):
            if p.is_file():
                rel = p.relative_to(self.root).as_posix()
                docs.append(
                    {
                        "path": rel,
                        "category": rel.split("/")[0],
                        "size_bytes": p.stat().st_size,
                    }
                )
        return docs

    def get_document_preview(self, rel_path: str) -> dict[str, Any]:
        full = (self.root / rel_path).resolve()
        root_resolved = self.root.resolve()
        if not str(full).startswith(str(root_resolved)) or not full.is_file():
            raise FileNotFoundError(f"Document not found: {rel_path}")
        content = full.read_text(encoding="utf-8-sig")
        return {
            "path": rel_path,
            "lines": [
                {"line": idx, "text": line}
                for idx, line in enumerate(content.splitlines(), start=1)
            ],
            "raw": content,
        }
