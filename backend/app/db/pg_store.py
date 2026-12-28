"""Serverless-friendly PostgreSQL repository (psycopg v3) for Vercel Functions + Neon/Supabase.

Matches `LocalStore` interface so all FastAPI routers switch transparently:
- Uses Postgres when `POSTGRES_URL` (Vercel Marketplace/Neon) or `MIRROR_USE_POSTGRES=true` is set.
- Falls back to SQLite WAL (`LocalStore`) for zero-setup local development and pytest.
"""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from app.schemas.events import TelemetryEventIn


def _normalize_pg_url(raw: str) -> str:
    url = raw.strip()
    if url.startswith("postgresql+asyncpg://"):
        url = "postgresql://" + url.removeprefix("postgresql+asyncpg://")
    elif url.startswith("postgresql+psycopg://"):
        url = "postgresql://" + url.removeprefix("postgresql+psycopg://")
    elif url.startswith("postgres://"):
        url = "postgresql://" + url.removeprefix("postgres://")
    return url


class PostgresStore:
    def __init__(self, dsn: str) -> None:
        self.dsn = _normalize_pg_url(dsn)
        self._schema_ready = False

    def _connect(self):
        import psycopg  # imported lazily so SQLite-only test envs don't require live PG
        from psycopg.rows import dict_row

        return psycopg.connect(self.dsn, row_factory=dict_row, connect_timeout=8)

    def _ensure_schema(self) -> None:
        if self._schema_ready:
            return
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS telemetry_events (
                        id UUID PRIMARY KEY,
                        device_type VARCHAR(24) NOT NULL,
                        ts_bucket TIMESTAMPTZ NOT NULL,
                        app_category VARCHAR(24) NOT NULL,
                        switch_count INTEGER NOT NULL DEFAULT 0,
                        duration_sec INTEGER NOT NULL DEFAULT 0,
                        is_night BOOLEAN NOT NULL DEFAULT FALSE,
                        is_incognito_session BOOLEAN NOT NULL DEFAULT FALSE,
                        mood_tap VARCHAR(24),
                        event_tag VARCHAR(24),
                        created_at TIMESTAMPTZ NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS ix_telemetry_ts_category
                        ON telemetry_events(ts_bucket, app_category);
                    CREATE INDEX IF NOT EXISTS ix_telemetry_device_ts
                        ON telemetry_events(device_type, ts_bucket);

                    CREATE TABLE IF NOT EXISTS agent_traces (
                        run_id UUID PRIMARY KEY,
                        created_at TIMESTAMPTZ NOT NULL,
                        risk_level VARCHAR(16) NOT NULL,
                        risk_score DOUBLE PRECISION NOT NULL,
                        nudged BOOLEAN NOT NULL,
                        blocked_actions INTEGER NOT NULL,
                        payload_json JSONB NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS small_wins (
                        id UUID PRIMARY KEY,
                        title VARCHAR(120) NOT NULL,
                        completed BOOLEAN NOT NULL DEFAULT FALSE,
                        created_at TIMESTAMPTZ NOT NULL
                    );
                    """
                )
            conn.commit()
        self._schema_ready = True

    def insert_events(self, events: list[TelemetryEventIn]) -> int:
        self._ensure_schema()
        now = datetime.now(UTC)
        rows = [
            (
                str(uuid4()),
                ev.device_type,
                ev.ts_bucket.astimezone(UTC),
                ev.app_category,
                ev.switch_count,
                ev.duration_sec,
                bool(ev.is_night),
                bool(ev.is_incognito_session),
                ev.mood_tap,
                ev.event_tag,
                now,
            )
            for ev in events
        ]
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.executemany(
                    """
                    INSERT INTO telemetry_events (
                        id, device_type, ts_bucket, app_category, switch_count,
                        duration_sec, is_night, is_incognito_session,
                        mood_tap, event_tag, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    rows,
                )
            conn.commit()
        return len(rows)

    def list_events(self, limit: int = 5000) -> list[TelemetryEventIn]:
        self._ensure_schema()
        safe_limit = max(1, min(10000, limit))
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM telemetry_events ORDER BY ts_bucket DESC LIMIT %s",
                    (safe_limit,),
                )
                rows = cur.fetchall()
        return [
            TelemetryEventIn(
                device_type=r["device_type"],
                ts_bucket=r["ts_bucket"],
                app_category=r["app_category"],
                switch_count=r["switch_count"],
                duration_sec=r["duration_sec"],
                is_night=bool(r["is_night"]),
                is_incognito_session=bool(r["is_incognito_session"]),
                mood_tap=r["mood_tap"],
                event_tag=r["event_tag"],
            )
            for r in rows
        ]

    def save_trace(self, trace: dict[str, Any]) -> None:
        self._ensure_schema()
        now = datetime.now(UTC)
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO agent_traces (
                        run_id, created_at, risk_level, risk_score,
                        nudged, blocked_actions, payload_json
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb)
                    ON CONFLICT (run_id) DO UPDATE SET payload_json = EXCLUDED.payload_json
                    """,
                    (
                        trace["run_id"],
                        now,
                        trace["risk_level"],
                        float(trace["risk_score"]),
                        bool(trace["nudged"]),
                        int(trace["blocked_actions"]),
                        json.dumps(trace),
                    ),
                )
            conn.commit()

    def list_traces(self, limit: int = 20) -> list[dict[str, Any]]:
        self._ensure_schema()
        safe_limit = max(1, min(100, limit))
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT payload_json FROM agent_traces ORDER BY created_at DESC LIMIT %s",
                    (safe_limit,),
                )
                rows = cur.fetchall()
        return [
            r["payload_json"]
            if isinstance(r["payload_json"], dict)
            else json.loads(r["payload_json"])
            for r in rows
        ]

    def add_small_win(self, title: str, completed: bool = False) -> dict[str, Any]:
        self._ensure_schema()
        win_id = str(uuid4())
        now = datetime.now(UTC)
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO small_wins (id, title, completed, created_at)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (win_id, title.strip(), bool(completed), now),
                )
            conn.commit()
        return {
            "id": win_id,
            "title": title.strip(),
            "completed": completed,
            "created_at": now.isoformat().replace("+00:00", "Z"),
        }

    def list_small_wins(self, limit: int = 30) -> list[dict[str, Any]]:
        self._ensure_schema()
        safe_limit = max(1, min(200, limit))
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, title, completed, created_at
                    FROM small_wins ORDER BY created_at DESC LIMIT %s
                    """,
                    (safe_limit,),
                )
                rows = cur.fetchall()
        return [
            {
                "id": str(r["id"]),
                "title": r["title"],
                "completed": bool(r["completed"]),
                "created_at": r["created_at"].astimezone(UTC).isoformat().replace("+00:00", "Z"),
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
        self._ensure_schema()
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) AS c FROM telemetry_events")
                ev_count = int(cur.fetchone()["c"])
                cur.execute("SELECT COUNT(*) AS c FROM agent_traces")
                tr_count = int(cur.fetchone()["c"])
                cur.execute("SELECT COUNT(*) AS c FROM small_wins")
                sw_count = int(cur.fetchone()["c"])
                cur.execute("DELETE FROM telemetry_events")
                cur.execute("DELETE FROM agent_traces")
                cur.execute("DELETE FROM small_wins")
            conn.commit()
        return {
            "deleted_events": ev_count,
            "deleted_traces": tr_count,
            "deleted_small_wins": sw_count,
        }


def resolve_postgres_dsn() -> str | None:
    """Return a Neon/Supabase/Vercel Postgres DSN if explicitly configured in env."""
    for key in ("POSTGRES_URL", "NEON_DATABASE_URL"):
        val = os.environ.get(key, "").strip()
        if val.startswith(("postgres://", "postgresql://", "postgresql+")):
            return val
    if os.environ.get("MIRROR_USE_POSTGRES", "").lower() in ("1", "true", "yes"):
        val = os.environ.get("DATABASE_URL", "").strip()
        if val.startswith(("postgres://", "postgresql://", "postgresql+")):
            return val
    return None
