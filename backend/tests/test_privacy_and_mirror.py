from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.local_store import LocalStore, get_store
from app.main import app
from app.schemas.events import MirrorCheckRequest
from app.services.mirror_rules import evaluate_mirror_risk

client = TestClient(app)


def _reset_store(tmp_path: Path) -> LocalStore:
    settings = get_settings()
    settings.sqlite_db_path = str(tmp_path / "test_mirrorloop.db")
    store = get_store(settings.sqlite_db_path)
    store.wipe_all()
    return store


def test_health_endpoint() -> None:
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["privacy_mode"] == "strict_no_urls"
    assert res.headers.get("X-MirrorLoop-Privacy") == "strict_no_urls"


def test_privacy_contract_rejects_raw_url_and_title() -> None:
    res = client.post(
        "/api/v1/events/batch",
        json={
            "events": [
                {
                    "device_type": "android",
                    "ts_bucket": "2027-01-05T23:40:00Z",
                    "app_category": "browser",
                    "switch_count": 9,
                    "duration_sec": 180,
                    "is_night": True,
                    "url": "https://example.com/private-page",
                }
            ]
        },
    )
    assert res.status_code == 422


def test_batch_ingest_and_summary(tmp_path: Path) -> None:
    _reset_store(tmp_path)
    res = client.post(
        "/api/v1/events/batch",
        json={
            "events": [
                {
                    "device_type": "android",
                    "ts_bucket": "2027-01-05T23:40:00Z",
                    "app_category": "browser",
                    "switch_count": 9,
                    "duration_sec": 240,
                    "is_night": True,
                    "is_incognito_session": True,
                    "mood_tap": "lonely",
                    "event_tag": "slip_reset",
                },
                {
                    "device_type": "desktop_chrome",
                    "ts_bucket": "2027-01-06T10:15:00Z",
                    "app_category": "coding",
                    "switch_count": 2,
                    "duration_sec": 900,
                    "is_night": False,
                    "is_incognito_session": False,
                    "mood_tap": "focused",
                    "event_tag": "small_win_done",
                },
            ]
        },
    )
    assert res.status_code == 200
    assert res.json()["accepted"] == 2
    assert res.json()["stored_total"] == 2

    summary = client.get("/api/v1/insights/summary")
    assert summary.status_code == 200
    body = summary.json()
    assert body["total_events"] == 2
    assert body["incognito_event_count"] == 1
    assert body["small_wins_count"] == 1
    assert body["slip_resets_count"] == 1


def test_calm_mirror_risk_and_cooldown_suppression() -> None:
    high = evaluate_mirror_risk(
        MirrorCheckRequest(
            hour_local=23,
            recent_switches_10m=9,
            recent_incognito_flag=True,
            mood_tap="lonely",
            alerts_sent_today=0,
            minutes_since_last_alert=None,
        )
    )
    assert high.risk_level == "high"
    assert high.should_nudge is True
    assert "rapid_app_switching" in high.top_triggers

    suppressed = evaluate_mirror_risk(
        MirrorCheckRequest(
            hour_local=23,
            recent_switches_10m=9,
            recent_incognito_flag=True,
            mood_tap="lonely",
            alerts_sent_today=1,
            minutes_since_last_alert=15,
        ),
        cooldown_minutes=45,
    )
    assert suppressed.should_nudge is False
    assert suppressed.suppressed_reason == "cooldown_active"


def test_mirror_tone_toggle_gentle_vs_data() -> None:
    gentle = client.post(
        "/api/v1/mirror/check",
        json={
            "hour_local": 23,
            "recent_switches_10m": 9,
            "recent_incognito_flag": True,
            "mood_tap": "lonely",
            "tone": "gentle",
        },
    )
    assert gentle.status_code == 200
    assert gentle.json()["tone"] == "gentle"
    assert "Hey" in gentle.json()["mirror_message"]

    data = client.post(
        "/api/v1/mirror/check",
        json={
            "hour_local": 23,
            "recent_switches_10m": 9,
            "recent_incognito_flag": True,
            "mood_tap": "lonely",
            "tone": "data",
        },
    )
    assert data.status_code == 200
    assert data.json()["tone"] == "data"
    assert "switches_10m=9" in data.json()["mirror_message"]
    assert "risk=" in data.json()["mirror_message"]
