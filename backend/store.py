from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from backend.models import AuditLogEntry, JobRecord


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class DurableStore:
    """SQLite-backed durable checkpoint & idempotency store for Amber Computer.

    Survives process restarts and guarantees side-effecting actions (vendor emails,
    PO releases, log mutations) are executed at most once via idempotency keys.
    """

    def __init__(self, db_path: str | Path = "data/amber_state.db") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    job_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    checkpoint_version INTEGER NOT NULL DEFAULT 1,
                    payload_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS idempotency_keys (
                    idem_key TEXT PRIMARY KEY,
                    job_id TEXT NOT NULL,
                    action_type TEXT NOT NULL,
                    executed_at TEXT NOT NULL,
                    result_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS audit_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    log_id TEXT UNIQUE NOT NULL,
                    job_id TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    sim_day INTEGER NOT NULL,
                    actor TEXT NOT NULL,
                    action TEXT NOT NULL,
                    detail TEXT NOT NULL,
                    idempotency_key TEXT,
                    deduplicated INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS sent_communications (
                    comm_id TEXT PRIMARY KEY,
                    job_id TEXT NOT NULL,
                    idempotency_key TEXT UNIQUE NOT NULL,
                    channel TEXT NOT NULL,
                    recipient TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    body TEXT NOT NULL,
                    sent_at TEXT NOT NULL,
                    approved_by TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS issued_pos (
                    po_number TEXT PRIMARY KEY,
                    job_id TEXT NOT NULL,
                    idempotency_key TEXT UNIQUE NOT NULL,
                    vendor_name TEXT NOT NULL,
                    package_id TEXT NOT NULL,
                    amount_usd REAL NOT NULL,
                    delivery_date TEXT NOT NULL,
                    issued_at TEXT NOT NULL,
                    approved_by TEXT NOT NULL
                );
                """
            )

    def save_job(self, job: JobRecord) -> JobRecord:
        job.updated_at = utc_now_iso()
        job.checkpoint_version += 1
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO jobs (job_id, status, created_at, updated_at, checkpoint_version, payload_json)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(job_id) DO UPDATE SET
                    status = excluded.status,
                    updated_at = excluded.updated_at,
                    checkpoint_version = excluded.checkpoint_version,
                    payload_json = excluded.payload_json
                """,
                (
                    job.job_id,
                    job.status.value,
                    job.created_at,
                    job.updated_at,
                    job.checkpoint_version,
                    job.model_dump_json(),
                ),
            )
        return job

    def get_job(self, job_id: str) -> Optional[JobRecord]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT payload_json FROM jobs WHERE job_id = ?", (job_id,)
            ).fetchone()
            if not row:
                return None
            return JobRecord.model_validate_json(row["payload_json"])

    def list_jobs(self) -> list[JobRecord]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT payload_json FROM jobs ORDER BY updated_at DESC"
            ).fetchall()
            return [JobRecord.model_validate_json(r["payload_json"]) for r in rows]

    def has_idempotency_key(self, idem_key: str) -> Optional[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT result_json, executed_at FROM idempotency_keys WHERE idem_key = ?",
                (idem_key,),
            ).fetchone()
            if not row:
                return None
            return {
                "executed_at": row["executed_at"],
                "result": json.loads(row["result_json"]),
            }

    def record_idempotency_key(
        self, idem_key: str, job_id: str, action_type: str, result: dict[str, Any]
    ) -> bool:
        """Returns True if newly recorded, False if key already existed (idempotent skip)."""
        with self._lock, self._connect() as conn:
            try:
                conn.execute(
                    """
                    INSERT INTO idempotency_keys (idem_key, job_id, action_type, executed_at, result_json)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (idem_key, job_id, action_type, utc_now_iso(), json.dumps(result)),
                )
                return True
            except sqlite3.IntegrityError:
                return False

    def append_audit(self, entry: AuditLogEntry) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO audit_logs
                (log_id, job_id, timestamp, sim_day, actor, action, detail, idempotency_key, deduplicated)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry.log_id,
                    entry.job_id,
                    entry.timestamp,
                    entry.sim_day,
                    entry.actor,
                    entry.action,
                    entry.detail,
                    entry.idempotency_key,
                    1 if entry.deduplicated else 0,
                ),
            )

    def get_audit_logs(self, job_id: str) -> list[AuditLogEntry]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM audit_logs WHERE job_id = ? ORDER BY id ASC", (job_id,)
            ).fetchall()
            return [
                AuditLogEntry(
                    log_id=r["log_id"],
                    job_id=r["job_id"],
                    timestamp=r["timestamp"],
                    sim_day=r["sim_day"],
                    actor=r["actor"],
                    action=r["action"],
                    detail=r["detail"],
                    idempotency_key=r["idempotency_key"],
                    deduplicated=bool(r["deduplicated"]),
                )
                for r in rows
            ]

    def record_sent_email(
        self,
        comm_id: str,
        job_id: str,
        idem_key: str,
        recipient: str,
        subject: str,
        body: str,
        approved_by: str,
    ) -> bool:
        with self._lock, self._connect() as conn:
            try:
                conn.execute(
                    """
                    INSERT INTO sent_communications
                    (comm_id, job_id, idempotency_key, channel, recipient, subject, body, sent_at, approved_by)
                    VALUES (?, ?, ?, 'email', ?, ?, ?, ?, ?)
                    """,
                    (comm_id, job_id, idem_key, recipient, subject, body, utc_now_iso(), approved_by),
                )
                return True
            except sqlite3.IntegrityError:
                return False

    def list_sent_emails(self, job_id: Optional[str] = None) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            if job_id:
                rows = conn.execute(
                    "SELECT * FROM sent_communications WHERE job_id = ? ORDER BY sent_at DESC",
                    (job_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM sent_communications ORDER BY sent_at DESC"
                ).fetchall()
            return [dict(r) for r in rows]

    def record_issued_po(
        self,
        po_number: str,
        job_id: str,
        idem_key: str,
        vendor_name: str,
        package_id: str,
        amount_usd: float,
        delivery_date: str,
        approved_by: str,
    ) -> bool:
        with self._lock, self._connect() as conn:
            try:
                conn.execute(
                    """
                    INSERT INTO issued_pos
                    (po_number, job_id, idempotency_key, vendor_name, package_id, amount_usd, delivery_date, issued_at, approved_by)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        po_number,
                        job_id,
                        idem_key,
                        vendor_name,
                        package_id,
                        amount_usd,
                        delivery_date,
                        utc_now_iso(),
                        approved_by,
                    ),
                )
                return True
            except sqlite3.IntegrityError:
                return False

    def list_issued_pos(self, job_id: Optional[str] = None) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            if job_id:
                rows = conn.execute(
                    "SELECT * FROM issued_pos WHERE job_id = ? ORDER BY issued_at DESC",
                    (job_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM issued_pos ORDER BY issued_at DESC"
                ).fetchall()
            return [dict(r) for r in rows]

    def reset_all(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                DELETE FROM jobs;
                DELETE FROM idempotency_keys;
                DELETE FROM audit_logs;
                DELETE FROM sent_communications;
                DELETE FROM issued_pos;
                """
            )
