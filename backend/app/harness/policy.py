"""Policy Gate: enforces strict tool allowlist, privacy rules, and safety budgets."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.harness.contracts import AgentState, HarnessBudget, PlannedAction

FORBIDDEN_PRIVACY_KEYS = frozenset(
    {
        "url",
        "raw_url",
        "title",
        "page_title",
        "domain",
        "hostname",
        "query",
        "search_query",
        "screenshot",
        "keystroke",
        "message_content",
        "clipboard",
    }
)


@dataclass
class PolicyDecision:
    allowed: bool
    reason: str


def _contains_forbidden_key(obj: Any) -> str | None:
    if isinstance(obj, dict):
        for key, value in obj.items():
            if str(key).lower() in FORBIDDEN_PRIVACY_KEYS:
                return str(key)
            nested = _contains_forbidden_key(value)
            if nested:
                return nested
    elif isinstance(obj, list):
        for item in obj:
            nested = _contains_forbidden_key(item)
            if nested:
                return nested
    return None


class PolicyGate:
    """Every planner action MUST pass this gate before execution."""

    def __init__(self, allowed_tools: frozenset[str], budget: HarnessBudget) -> None:
        self.allowed_tools = allowed_tools
        self.budget = budget

    def check_state_privacy(self, state: AgentState) -> PolicyDecision:
        bad_key = _contains_forbidden_key(state.extra_metadata)
        if bad_key:
            return PolicyDecision(False, f"privacy_violation:forbidden_state_key:{bad_key}")
        return PolicyDecision(True, "state_privacy_ok")

    def check_action(
        self,
        action: PlannedAction,
        state: AgentState,
        tool_calls_used: int,
    ) -> PolicyDecision:
        # 1. Tool allowlist
        if action.tool_name not in self.allowed_tools:
            return PolicyDecision(False, f"unregistered_or_disallowed_tool:{action.tool_name}")

        # 2. Tool-call budget
        if tool_calls_used >= self.budget.max_tool_calls:
            return PolicyDecision(False, "tool_call_budget_exceeded")

        # 3. Privacy check on tool arguments (prevents LLM prompt-injection exfiltration)
        bad_key = _contains_forbidden_key(action.arguments)
        if bad_key:
            return PolicyDecision(False, f"privacy_violation:forbidden_arg_key:{bad_key}")

        # 4. Nudge anti-spam / anti-burnout guardrails
        if action.tool_name == "send_calm_nudge":
            if state.alerts_sent_today >= self.budget.max_alerts_per_day:
                return PolicyDecision(False, "daily_alert_cap_reached")
            if (
                state.minutes_since_last_alert is not None
                and state.minutes_since_last_alert < self.budget.cooldown_minutes
            ):
                return PolicyDecision(False, "cooldown_active")

        return PolicyDecision(True, "allowed")
