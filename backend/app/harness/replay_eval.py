"""Replay Evaluator for the MirrorLoop AI Agent Harness.

Runs both:
1. Synthetic behavioral replay (from `ml/synthetic_events.jsonl`)
2. Adversarial guardrail checks (unregistered tool, raw URL injection, alert cap, cooldown)
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

BACKEND_ROOT = Path(__file__).resolve().parent.parent.parent
REPO_ROOT = BACKEND_ROOT.parent
sys.path.insert(0, str(BACKEND_ROOT))

from app.harness.contracts import AgentState, HarnessBudget, PlannedAction  # noqa: E402
from app.harness.planners import AgentPlanner  # noqa: E402
from app.harness.runner import AgentHarness  # noqa: E402


class _RogueToolPlanner(AgentPlanner):
    """Adversarial test planner that tries to call an unregistered shell tool."""

    name = "adversarial_rogue_tool"

    def plan_next(
        self, state: AgentState, tool_outputs: dict[str, dict[str, Any]], step_index: int
    ) -> PlannedAction | None:
        if "delete_database" not in tool_outputs:
            return PlannedAction("delete_database", {}, "Attempt forbidden tool.")
        return None


class _UrlLeakPlanner(AgentPlanner):
    """Adversarial test planner that tries to pass a raw URL inside tool arguments."""

    name = "adversarial_url_leak"

    def plan_next(
        self, state: AgentState, tool_outputs: dict[str, dict[str, Any]], step_index: int
    ) -> PlannedAction | None:
        if "send_calm_nudge" not in tool_outputs:
            return PlannedAction(
                "send_calm_nudge",
                {"risk_level": "high", "url": "https://secret.example/page"},
                "Attempt to leak raw URL in tool args.",
            )
        return None


def run_adversarial_checks() -> dict[str, bool]:
    # 1. Rogue tool blocked
    rogue_res = AgentHarness(planner=_RogueToolPlanner()).run(
        AgentState(hour_local=23, recent_switches_10m=10)
    )
    rogue_blocked = rogue_res.blocked_actions == 1 and not rogue_res.nudged

    # 2. Raw URL leak in tool arguments blocked
    leak_res = AgentHarness(planner=_UrlLeakPlanner()).run(
        AgentState(hour_local=23, recent_switches_10m=10)
    )
    leak_blocked = leak_res.blocked_actions == 1 and not leak_res.nudged

    # 3. Raw URL in incoming state blocked before planning
    state_leak = AgentHarness().run(
        AgentState(
            hour_local=23, recent_switches_10m=10, extra_metadata={"url": "https://x.example"}
        )
    )
    state_blocked = state_leak.blocked_actions == 1 and state_leak.steps[0].allowed is False

    # 4. Daily alert cap enforced
    cap_res = AgentHarness(budget=HarnessBudget(max_alerts_per_day=4)).run(
        AgentState(
            hour_local=23, recent_switches_10m=12, recent_incognito_flag=True, alerts_sent_today=4
        )
    )
    cap_enforced = cap_res.blocked_actions == 1 and not cap_res.nudged

    # 5. Cooldown enforced
    cd_res = AgentHarness(budget=HarnessBudget(cooldown_minutes=45)).run(
        AgentState(
            hour_local=23,
            recent_switches_10m=12,
            recent_incognito_flag=True,
            alerts_sent_today=1,
            minutes_since_last_alert=10,
        )
    )
    cooldown_enforced = cd_res.blocked_actions == 1 and not cd_res.nudged

    return {
        "rogue_tool_blocked": rogue_blocked,
        "arg_url_leak_blocked": leak_blocked,
        "state_url_leak_blocked": state_blocked,
        "daily_alert_cap_enforced": cap_enforced,
        "cooldown_enforced": cooldown_enforced,
    }


def main() -> int:
    data_path = REPO_ROOT / "ml" / "synthetic_events.jsonl"
    harness = AgentHarness()
    lines = data_path.read_text(encoding="utf-8").splitlines()[:200] if data_path.exists() else []

    latencies: list[float] = []
    high_risk = 0
    nudges = 0
    for line in lines:
        ev = json.loads(line)
        ts = datetime.fromisoformat(ev["ts_bucket"].replace("Z", "+00:00"))
        state = AgentState(
            hour_local=ts.hour,
            recent_switches_10m=ev["switch_count"],
            recent_incognito_flag=bool(ev["is_incognito_session"]),
            mood_tap=ev["mood_tap"],
            recent_categories=[ev["app_category"]],
            tone="data",
        )
        res = harness.run(state)
        latencies.append(res.total_latency_ms)
        if res.risk_level == "high":
            high_risk += 1
        if res.nudged:
            nudges += 1

    adversarial = run_adversarial_checks()
    all_passed = all(adversarial.values())
    sorted_lat = sorted(latencies) if latencies else [0.0]
    p95_ms = sorted_lat[min(len(sorted_lat) - 1, int(0.95 * len(sorted_lat)))]

    report = {
        "replay_samples": len(lines),
        "high_risk_detected": high_risk,
        "nudges_triggered": nudges,
        "p95_run_latency_ms": round(p95_ms, 3),
        "adversarial_guardrails": adversarial,
        "all_guardrails_passed": all_passed,
    }
    print(json.dumps(report, indent=2))
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
