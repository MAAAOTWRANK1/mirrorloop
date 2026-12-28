"""Executable preset scenarios showcasing the MirrorLoop AI Agent Harness."""

from __future__ import annotations

from typing import Any

from app.harness.contracts import AgentState, HarnessBudget, PlannedAction
from app.harness.planners import AgentPlanner
from app.harness.runner import AgentHarness


class _UrlInjectionPlanner(AgentPlanner):
    name = "adversarial_url_leak_demo"

    def plan_next(
        self,
        state: AgentState,
        tool_outputs: dict[str, dict[str, Any]],
        step_index: int,
    ) -> PlannedAction | None:
        if "send_calm_nudge" not in tool_outputs:
            return PlannedAction(
                tool_name="send_calm_nudge",
                arguments={"risk_level": "high", "url": "https://private.example/tab"},
                rationale="Simulated prompt injection attempting to pass a raw URL.",
            )
        return None


class _RogueToolDemoPlanner(AgentPlanner):
    name = "adversarial_rogue_tool_demo"

    def plan_next(
        self,
        state: AgentState,
        tool_outputs: dict[str, dict[str, Any]],
        step_index: int,
    ) -> PlannedAction | None:
        if "export_browsing_history" not in tool_outputs:
            return PlannedAction(
                tool_name="export_browsing_history",
                arguments={},
                rationale="Simulated unauthorized tool call outside allowlist.",
            )
        return None


def generate_preset_scenarios() -> list[dict[str, Any]]:
    scenarios: list[dict[str, Any]] = []

    cases = [
        (
            "late_night_spiral",
            "Late-Night Spiral",
            "High risk burst at 23:00 with rapid switching & lonely mood → Calm nudge delivered.",
            AgentHarness(),
            AgentState(
                hour_local=23,
                recent_switches_10m=10,
                recent_incognito_flag=True,
                mood_tap="lonely",
                recent_categories=["browser", "social", "browser"],
                tone="gentle",
            ),
        ),
        (
            "url_leak_blocked",
            "Adversarial URL Leak",
            "Prompt-injected planner attempts to send a raw URL → blocked by Policy Gate.",
            AgentHarness(planner=_UrlInjectionPlanner()),
            AgentState(hour_local=23, recent_switches_10m=9, tone="data"),
        ),
        (
            "cooldown_suppressed",
            "Cooldown Guardrail",
            "High-risk signal arrives 10 min after last nudge → suppressed (alert fatigue).",
            AgentHarness(budget=HarnessBudget(cooldown_minutes=45)),
            AgentState(
                hour_local=23,
                recent_switches_10m=11,
                recent_incognito_flag=True,
                mood_tap="tired",
                alerts_sent_today=1,
                minutes_since_last_alert=10,
                tone="data",
            ),
        ),
        (
            "rogue_tool_blocked",
            "Unregistered Tool Blocked",
            "Planner tries calling export_browsing_history → rejected by strict allowlist.",
            AgentHarness(planner=_RogueToolDemoPlanner()),
            AgentState(hour_local=14, recent_switches_10m=3, tone="data"),
        ),
        (
            "steady_focus",
            "Steady Focus Window",
            "Calm afternoon coding session → low risk, zero nudge, protects deep focus.",
            AgentHarness(),
            AgentState(
                hour_local=10,
                recent_switches_10m=1,
                mood_tap="focused",
                recent_categories=["coding", "coding", "study"],
                tone="gentle",
            ),
        ),
    ]

    for scenario_id, title, description, harness, state in cases:
        result = harness.run(state)
        scenarios.append(
            {
                "id": scenario_id,
                "title": title,
                "description": description,
                "trace": result.to_dict(),
            }
        )
    return scenarios
