"""Pluggable agent planners (deterministic default + optional LLM adapter)."""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from typing import Any

from app.harness.contracts import AgentState, PlannedAction


class AgentPlanner(ABC):
    name: str

    @abstractmethod
    def plan_next(
        self,
        state: AgentState,
        tool_outputs: dict[str, dict[str, Any]],
        step_index: int,
    ) -> PlannedAction | None:
        """Return the next tool action to execute, or None to finish."""
        raise NotImplementedError


class DeterministicRulePlanner(AgentPlanner):
    """Zero-cost, reproducible default planner for CI, offline dev, and fallback."""

    name = "deterministic_rule_v1"

    def plan_next(
        self,
        state: AgentState,
        tool_outputs: dict[str, dict[str, Any]],
        step_index: int,
    ) -> PlannedAction | None:
        if "score_risk_window" not in tool_outputs:
            return PlannedAction(
                tool_name="score_risk_window",
                arguments={},
                rationale="Measure current crash-window risk first.",
            )

        if "get_recent_pattern" not in tool_outputs and state.recent_categories:
            return PlannedAction(
                tool_name="get_recent_pattern",
                arguments={},
                rationale="Check coarse category drift ratio before deciding on a nudge.",
            )

        risk = tool_outputs["score_risk_window"]
        level = risk["risk_level"]
        if level in ("elevated", "high") and "send_calm_nudge" not in tool_outputs:
            return PlannedAction(
                tool_name="send_calm_nudge",
                arguments={
                    "risk_level": level,
                    "risk_score": risk["risk_score"],
                    "signals": risk["signals"],
                },
                rationale=f"Risk level is {level}; propose a calm, budget-gated mirror nudge.",
            )

        if "suggest_small_win" not in tool_outputs:
            return PlannedAction(
                tool_name="suggest_small_win",
                arguments={},
                rationale="Offer one tiny, low-friction step or clean rest prompt.",
            )

        return None


class OptionalOpenAICompatPlanner(AgentPlanner):
    """Optional adapter for Ollama / OpenAI / Gemini OpenAI-compatible endpoints.

    Always bounded by the Harness PolicyGate; safely falls back to
    `DeterministicRulePlanner` when no API key/endpoint is configured or on failure.
    """

    name = "openai_compat_with_fallback"

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        available_tools: list[dict[str, str]] | None = None,
    ) -> None:
        self.base_url = (base_url or "").rstrip("/")
        self.api_key = api_key or ""
        self.model = model or ""
        self.available_tools = available_tools or []
        self._fallback = DeterministicRulePlanner()

    def plan_next(
        self,
        state: AgentState,
        tool_outputs: dict[str, dict[str, Any]],
        step_index: int,
    ) -> PlannedAction | None:
        if not self.base_url or not self.model:
            return self._fallback.plan_next(state, tool_outputs, step_index)

        try:
            import urllib.request

            prompt = {
                "state": {
                    "hour_local": state.hour_local,
                    "recent_switches_10m": state.recent_switches_10m,
                    "mood_tap": state.mood_tap,
                    "tone": state.tone,
                },
                "completed_tools": list(tool_outputs.keys()),
                "available_tools": self.available_tools,
                "instruction": (
                    'Reply with JSON {"tool_name": str|null, "arguments": {}, "rationale": str}'
                ),
            }
            body = json.dumps(
                {
                    "model": self.model,
                    "messages": [{"role": "user", "content": json.dumps(prompt)}],
                    "temperature": 0.0,
                }
            ).encode("utf-8")
            headers = {"Content-Type": "application/json"}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            req = urllib.request.Request(
                f"{self.base_url}/chat/completions",
                data=body,
                headers=headers,
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            content = data["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            if not parsed.get("tool_name"):
                return None
            return PlannedAction(
                tool_name=str(parsed["tool_name"]),
                arguments=dict(parsed.get("arguments") or {}),
                rationale=str(parsed.get("rationale") or "llm_selected"),
            )
        except Exception:
            return self._fallback.plan_next(state, tool_outputs, step_index)
