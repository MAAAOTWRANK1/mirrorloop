"""Local SQLite WAL repository for zero-Docker persistence across API restarts.

Postgres SQLAlchemy models live in `app/db/models.py` for cloud production.
This lightweight WAL store keeps local privacy-safe events, Small Wins, and
Agent Harness traces durable with instant `export_all()` and `wipe_all()` support.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.schemas.events import TelemetryEventIn


class LocalStore:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS telemetry_events (
                    id TEXT PRIMARY KEY,
                    device_type TEXT NOT NULL,
                    ts_bucket TEXT NOT NULL,
                    app_category TEXT NOT NULL,
                    switch_count INTEGER NOT NULL,
                    duration_sec INTEGER NOT NULL,
                    is_night INTEGER NOT NULL,
                    is_incognito_session INTEGER NOT NULL,
                    mood_tap TEXT,
                    event_tag TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS ix_local_events_ts ON telemetry_events(ts_bucket);

                CREATE TABLE IF NOT EXISTS agent_traces (
                    run_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    risk_level TEXT NOT NULL,
                    risk_score REAL NOT NULL,
                    nudged INTEGER NOT NULL,
                    blocked_actions INTEGER NOT NULL,
                    payload_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS small_wins (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    completed INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                """
            )

    def insert_events(self, events: list[TelemetryEventIn]) -> int:
        now = datetime.now(UTC).isoformat().replace("+00:00", "Z")
        rows = [
            (
                str(uuid4()),
                ev.device_type,
                ev.ts_bucket.astimezone(UTC).isoformat().replace("+00:00", "Z"),
                ev.app_category,
                ev.switch_count,
                ev.duration_sec,
                int(ev.is_night),
                int(ev.is_incognito_session),
                ev.mood_tap,
                ev.event_tag,
                now,
            )
            for ev in events
        ]
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT INTO telemetry_events (
                    id, device_type, ts_bucket, app_category, switch_count,
                    duration_sec, is_night, is_incognito_session, mood_tap, event_tag, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
        return len(rows)

    def list_events(self, limit: int = 5000) -> list[TelemetryEventIn]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM telemetry_events ORDER BY ts_bucket DESC LIMIT ?",
                (max(1, min(10000, limit)),),
            ).fetchall()
        result: list[TelemetryEventIn] = []
        for r in rows:
            result.append(
                TelemetryEventIn(
                    device_type=r["device_type"],
                    ts_bucket=datetime.fromisoformat(r["ts_bucket"].replace("Z", "+00:00")),
                    app_category=r["app_category"],
                    switch_count=r["switch_count"],
                    duration_sec=r["duration_sec"],
                    is_night=bool(r["is_night"]),
                    is_incognito_session=bool(r["is_incognito_session"]),
                    mood_tap=r["mood_tap"],
                    event_tag=r["event_tag"],
                )
            )
        return result

    def save_trace(self, trace: dict[str, Any]) -> None:
        now = datetime.now(UTC).isoformat().replace("+00:00", "Z")
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO agent_traces (
                    run_id, created_at, risk_level, risk_score,
                    nudged, blocked_actions, payload_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    trace["run_id"],
                    now,
                    trace["risk_level"],
                    float(trace["risk_score"]),
                    int(bool(trace["nudged"])),
                    int(trace["blocked_actions"]),
                    json.dumps(trace),
                ),
            )

    def list_traces(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT payload_json FROM agent_traces ORDER BY created_at DESC LIMIT ?",
                (max(1, min(100, limit)),),
            ).fetchall()
        return [json.loads(r["payload_json"]) for r in rows]

    def add_small_win(self, title: str, completed: bool = False) -> dict[str, Any]:
        win_id = str(uuid4())
        now = datetime.now(UTC).isoformat().replace("+00:00", "Z")
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO small_wins (id, title, completed, created_at) VALUES (?, ?, ?, ?)",
                (win_id, title.strip(), int(completed), now),
            )
        return {"id": win_id, "title": title.strip(), "completed": completed, "created_at": now}

    def list_small_wins(self, limit: int = 30) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                (
                    "SELECT id, title, completed, created_at "
                    "FROM small_wins ORDER BY created_at DESC LIMIT ?"
                ),
                (max(1, min(200, limit)),),
            ).fetchall()
        return [
            {
                "id": r["id"],
                "title": r["title"],
                "completed": bool(r["completed"]),
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def export_all(self) -> dict[str, Any]:
        events = [ev.model_dump(mode="json") for ev in self.list_events(limit=10000)]
        traces = self.list_traces(limit=100)
        wins = self.list_small_wins(limit=200)
        return {
            "exported_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            "privacy_mode": "strict_no_urls",
            "counts": {
                "telemetry_events": len(events),
                "agent_traces": len(traces),
                "small_wins": len(wins),
            },
            "telemetry_events": events,
            "agent_traces": traces,
            "small_wins": wins,
        }

    def wipe_all(self) -> dict[str, int]:
        with self._connect() as conn:
            ev_count = conn.execute("SELECT COUNT(*) FROM telemetry_events").fetchone()[0]
            tr_count = conn.execute("SELECT COUNT(*) FROM agent_traces").fetchone()[0]
            sw_count = conn.execute("SELECT COUNT(*) FROM small_wins").fetchone()[0]
            conn.execute("DELETE FROM telemetry_events")
            conn.execute("DELETE FROM agent_traces")
            conn.execute("DELETE FROM small_wins")
        return {
            "deleted_events": int(ev_count),
            "deleted_traces": int(tr_count),
            "deleted_small_wins": int(sw_count),
        }


_DEFAULT_STORE: LocalStore | None = None
_DEFAULT_PG_STORE: Any = None


def get_store(db_path: str | Path):
    """Return `PostgresStore` when Vercel/Neon Postgres env is set, else `LocalStore`."""
    import os

    from app.db.pg_store import PostgresStore, resolve_postgres_dsn

    pg_dsn = resolve_postgres_dsn()
    if pg_dsn:
        global _DEFAULT_PG_STORE
        if _DEFAULT_PG_STORE is None or _DEFAULT_PG_STORE.dsn != pg_dsn:
            _DEFAULT_PG_STORE = PostgresStore(pg_dsn)
        return _DEFAULT_PG_STORE

    # On Vercel serverless read-only filesystem without Postgres yet, fall back to /tmp
    resolved = Path(db_path)
    if os.environ.get("VERCEL") and not resolved.is_absolute():
        resolved = Path("/tmp") / resolved.name

    global _DEFAULT_STORE
    if _DEFAULT_STORE is None or Path(_DEFAULT_STORE.db_path) != resolved:
        _DEFAULT_STORE = LocalStore(resolved)
    return _DEFAULT_STORE
