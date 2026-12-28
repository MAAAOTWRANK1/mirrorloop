"""Verify Alembic migration script matches SQLAlchemy ORM metadata & compiles offline."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from app.db.models import Base
from app.harness.contracts import AgentState
from app.harness.planners import OptionalOpenAICompatPlanner

BACKEND_ROOT = Path(__file__).resolve().parent.parent


def test_orm_metadata_contains_core_tables() -> None:
    tables = set(Base.metadata.tables.keys())
    assert {"telemetry_events", "mirror_alerts", "small_wins"}.issubset(tables)


def test_alembic_offline_sql_generation() -> None:
    alembic_exe = Path(sys.executable).parent / (
        "alembic.exe" if sys.platform == "win32" else "alembic"
    )
    if not alembic_exe.exists():
        alembic_cmd = [sys.executable, "-m", "alembic"]
    else:
        alembic_cmd = [str(alembic_exe)]

    proc = subprocess.run(
        [*alembic_cmd, "upgrade", "head", "--sql"],
        cwd=str(BACKEND_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"Alembic offline SQL failed:\n{proc.stderr}"
    assert "CREATE TABLE telemetry_events" in proc.stdout
    assert "CREATE TABLE mirror_alerts" in proc.stdout
    assert "CREATE TABLE small_wins" in proc.stdout
    assert "ix_telemetry_ts_category" in proc.stdout


def test_optional_llm_planner_falls_back_gracefully() -> None:
    planner = OptionalOpenAICompatPlanner(
        base_url="http://127.0.0.1:1/v1",
        model="nonexistent-model",
    )
    action = planner.plan_next(AgentState(hour_local=23, recent_switches_10m=9), {}, 0)
    assert action is not None
    assert action.tool_name == "score_risk_window"
