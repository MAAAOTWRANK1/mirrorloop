from app.harness.contracts import AgentState
from app.harness.replay_eval import run_adversarial_checks
from app.harness.runner import AgentHarness


def test_harness_runs_full_trace_and_nudges_high_risk() -> None:
    harness = AgentHarness()
    result = harness.run(
        AgentState(
            hour_local=23,
            recent_switches_10m=10,
            recent_incognito_flag=True,
            mood_tap="lonely",
            recent_categories=["browser", "social", "browser"],
            tone="gentle",
        )
    )
    assert result.risk_level == "high"
    assert result.nudged is True
    assert result.blocked_actions == 0
    phases = [s.phase for s in result.steps]
    assert "observe" in phases
    assert "policy_check" in phases
    assert "tool_call" in phases
    assert phases[-1] == "complete"


def test_harness_data_tone_output() -> None:
    result = AgentHarness().run(
        AgentState(hour_local=23, recent_switches_10m=9, recent_incognito_flag=True, tone="data")
    )
    assert "switches_10m=9" in result.final_message
    assert "risk=" in result.final_message


def test_all_adversarial_guardrails_pass() -> None:
    checks = run_adversarial_checks()
    assert all(checks.values()), f"Failed guardrails: {checks}"
