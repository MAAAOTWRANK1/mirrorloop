"""Typed contracts for the MirrorLoop AI Agent Harness."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

Tone = Literal["gentle", "data"]
StepPhase = Literal["observe", "plan", "policy_check", "tool_call", "blocked", "complete"]


@dataclass
class AgentState:
    hour_local: int
    recent_switches_10m: int
    recent_incognito_flag: bool = False
    mood_tap: str | None = None
    active_focus_minutes_today: int = 0
    alerts_sent_today: int = 0
    minutes_since_last_alert: int | None = None
    tone: Tone = "gentle"
    recent_categories: list[str] = field(default_factory=list)
    extra_metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class HarnessBudget:
    max_steps: int = 6
    max_alerts_per_day: int = 4
    cooldown_minutes: int = 45
    max_tool_calls: int = 4


@dataclass
class PlannedAction:
    tool_name: str
    arguments: dict[str, Any]
    rationale: str


@dataclass
class TraceStep:
    step_index: int
    phase: StepPhase
    summary: str
    tool_name: str | None = None
    allowed: bool | None = None
    reason: str | None = None
    latency_ms: float = 0.0
    data: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AgentRunResult:
    run_id: str
    planner_name: str
    risk_score: float
    risk_level: Literal["low", "elevated", "high"]
    nudged: bool
    blocked_actions: int
    final_message: str
    suggested_micro_action: str
    total_latency_ms: float
    steps: list[TraceStep]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["steps"] = [s.to_dict() for s in self.steps]
        return payload
