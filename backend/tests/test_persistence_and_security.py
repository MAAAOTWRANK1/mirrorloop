from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.security import SlidingWindowRateLimiter
from app.db.local_store import get_store
from app.harness.contracts import AgentState
from app.harness.model_loader import score_with_ml_model
from app.main import app

client = TestClient(app)


def test_account_export_small_wins_and_wipe(tmp_path: Path) -> None:
    settings = get_settings()
    settings.sqlite_db_path = str(tmp_path / "account_test.db")
    get_store(settings.sqlite_db_path).wipe_all()

    win_res = client.post(
        "/api/v1/account/small-wins", json={"title": "Ship one test", "completed": True}
    )
    assert win_res.status_code == 200

    run_res = client.post(
        "/api/v1/agent/run",
        json={
            "hour_local": 23,
            "recent_switches_10m": 9,
            "recent_incognito_flag": True,
            "mood_tap": "lonely",
        },
    )
    assert run_res.status_code == 200
    trace = run_res.json()
    risk_steps = [
        s
        for s in trace["steps"]
        if s.get("tool_name") == "score_risk_window" and s["phase"] == "tool_call"
    ]
    assert risk_steps, "Expected score_risk_window tool execution"
    assert risk_steps[0]["data"]["model_source"].startswith("logistic_regression_l2@")

    traces_res = client.get("/api/v1/agent/traces?limit=5")
    assert traces_res.status_code == 200
    assert traces_res.json()["count"] >= 1

    export_res = client.get("/api/v1/account/export")
    assert export_res.status_code == 200
    exported = export_res.json()
    assert exported["privacy_mode"] == "strict_no_urls"
    assert exported["counts"]["small_wins"] == 1
    assert exported["counts"]["agent_traces"] == 1

    wipe_res = client.delete("/api/v1/account/data")
    assert wipe_res.status_code == 200
    assert wipe_res.json()["wiped"] is True
    assert wipe_res.json()["deleted_small_wins"] == 1
    assert wipe_res.json()["deleted_traces"] == 1


def test_agent_scenarios_endpoint_includes_blocked_attacks() -> None:
    res = client.get("/api/v1/agent/scenarios")
    assert res.status_code == 200
    scenarios = res.json()["scenarios"]
    assert len(scenarios) == 5
    by_id = {s["id"]: s for s in scenarios}
    assert by_id["url_leak_blocked"]["trace"]["blocked_actions"] == 1
    assert by_id["rogue_tool_blocked"]["trace"]["blocked_actions"] == 1
    assert by_id["cooldown_suppressed"]["trace"]["blocked_actions"] == 1
    assert by_id["late_night_spiral"]["trace"]["nudged"] is True
    assert by_id["steady_focus"]["trace"]["nudged"] is False


def test_ml_model_loader_returns_attributions() -> None:
    scored = score_with_ml_model(
        AgentState(
            hour_local=23, recent_switches_10m=10, recent_incognito_flag=True, mood_tap="lonely"
        )
    )
    assert scored is not None
    assert 0.0 <= scored["ml_probability"] <= 1.0
    assert len(scored["top_attributions"]) == 3


def test_rate_limiter_blocks_burst() -> None:
    limiter = SlidingWindowRateLimiter(max_requests=2, window_sec=60.0)
    assert limiter.check("ip1")[0] is True
    assert limiter.check("ip1")[0] is True
    allowed, retry = limiter.check("ip1")
    assert allowed is False
    assert retry >= 1
