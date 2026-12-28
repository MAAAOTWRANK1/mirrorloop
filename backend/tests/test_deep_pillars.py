import sys
from pathlib import Path

from fastapi.testclient import TestClient

from app.harness.redteam import run_redteam_suite
from app.main import app

ML_DIR = Path(__file__).resolve().parent.parent.parent / "ml"
sys.path.insert(0, str(ML_DIR))

from deep_ml import brier_score, compute_psi  # noqa: E402

client = TestClient(app)


def test_redteam_32_checks_all_pass() -> None:
    report = run_redteam_suite()
    assert report["total_checks"] == 32
    assert report["all_passed"] is True, f"Red-team failures: {report['failures']}"


def test_prometheus_metrics_endpoint() -> None:
    client.get("/health")
    res = client.get("/metrics")
    assert res.status_code == 200
    body = res.text
    assert "mirrorloop_requests_total" in body
    assert "mirrorloop_agent_blocked_total" in body
    assert "mirrorloop_privacy_rejections_total" in body


def test_brier_and_psi_math() -> None:
    assert brier_score([1, 0], [1.0, 0.0]) == 0.0
    assert brier_score([1, 0], [0.0, 1.0]) == 1.0
    assert compute_psi([0.1, 0.2, 0.3, 0.4, 0.5], [0.1, 0.2, 0.3, 0.4, 0.5]) == 0.0


def test_api_key_middleware_enforces_header_when_configured() -> None:
    from app.core.config import get_settings
    from app.main import create_app

    settings = get_settings()
    prev = settings.mirror_api_key
    settings.mirror_api_key = "test-secret-key"
    try:
        protected = TestClient(create_app())
        assert protected.get("/health").status_code == 200
        assert protected.get("/api/v1/agent/scenarios").status_code == 401
        assert (
            protected.get(
                "/api/v1/agent/scenarios", headers={"X-API-Key": "wrong-key"}
            ).status_code
            == 401
        )
        assert (
            protected.get(
                "/api/v1/agent/scenarios", headers={"X-API-Key": "test-secret-key"}
            ).status_code
            == 200
        )
    finally:
        settings.mirror_api_key = prev
