"""Strict allowlisted Tool Registry for the MirrorLoop Agent Harness."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app.harness.contracts import AgentState
from app.harness.model_loader import score_with_ml_model

ToolHandler = Callable[[AgentState, dict[str, Any]], dict[str, Any]]

RISK_MOODS = {"bored", "stuck", "tired", "lonely"}


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    handler: ToolHandler
    side_effect: bool = False


def _score_risk_window(state: AgentState, _args: dict[str, Any]) -> dict[str, Any]:
    score = 0.05
    signals: list[str] = []

    if state.hour_local >= 23 or state.hour_local <= 5:
        score += 0.25
        signals.append("late_night_window")
    elif state.hour_local in (6, 7):
        score += 0.10
        signals.append("morning_drift_window")

    if state.recent_switches_10m >= 8:
        score += 0.30
        signals.append("rapid_app_switching")
    elif state.recent_switches_10m >= 5:
        score += 0.15
        signals.append("moderate_app_switching")

    if state.recent_incognito_flag:
        score += 0.25
        signals.append("incognito_session_signal")

    if state.mood_tap in RISK_MOODS:
        score += 0.20
        signals.append(f"mood_{state.mood_tap}")

    if state.active_focus_minutes_today >= 300:
        score += 0.15
        signals.append("high_fatigue_burnout_zone")

    rule_score = round(min(1.0, score), 3)
    ml_out = score_with_ml_model(state)

    if ml_out is not None:
        # Calibrated blend: preserves interpretable rule safety while surfacing real ML forecasting
        blended = round(min(1.0, 0.70 * rule_score + 0.30 * float(ml_out["ml_probability"])), 3)
        model_source = ml_out["model_source"]
        top_attributions = ml_out["top_attributions"]
        ml_prob = ml_out["ml_probability"]
    else:
        blended = rule_score
        model_source = "heuristic_fallback"
        top_attributions = []
        ml_prob = None

    level = "high" if blended >= 0.65 else "elevated" if blended >= 0.35 else "low"
    return {
        "risk_score": blended,
        "rule_score": rule_score,
        "ml_probability": ml_prob,
        "model_source": model_source,
        "top_attributions": top_attributions,
        "risk_level": level,
        "signals": signals[:3],
    }


def _get_recent_pattern(state: AgentState, _args: dict[str, Any]) -> dict[str, Any]:
    distraction = {"social", "video", "browser", "chat"}
    cats = state.recent_categories or []
    drift_count = sum(1 for c in cats if c in distraction)
    return {
        "window_samples": len(cats),
        "drift_ratio": round(drift_count / len(cats), 2) if cats else 0.0,
        "high_velocity": state.recent_switches_10m >= 8,
    }


def _send_calm_nudge(state: AgentState, args: dict[str, Any]) -> dict[str, Any]:
    level = str(args.get("risk_level", "elevated"))
    score = float(args.get("risk_score", 0.5))
    signals = args.get("signals", [])
    if state.tone == "data":
        sig_str = ", ".join(signals) if signals else "none"
        message = (
            f"{state.hour_local:02d}:00 · switches_10m={state.recent_switches_10m} · "
            f"risk={score:.2f} ({level}). Signals: {sig_str}."
        )
        action = "action=pause_120s | reset_context=true" if level == "high" else "action=break_60s"
    elif level == "high":
        message = (
            f"Hey — it's {state.hour_local:02d}:00 and you switched apps "
            f"{state.recent_switches_10m}x in 10 minutes. Historically this is a crash window."
        )
        action = "Put the phone face-down for 2 minutes, drink water, or rest."
    else:
        message = "Heads up — a small drift pattern is starting. Catching it early saves energy."
        action = "Stand up for 60 seconds, then return to just one small step."
    return {"delivered": True, "message": message, "micro_action": action}


def _suggest_small_win(state: AgentState, _args: dict[str, Any]) -> dict[str, Any]:
    if state.mood_tap == "stuck":
        micro = "Write down just ONE tiny 2-minute step (not the whole plan) and start a timer."
    elif state.mood_tap == "tired" or state.hour_local >= 23:
        micro = "Save your progress and stop cleanly for today. Rest beats guilt-coding."
    else:
        micro = "Pick 1 small win you can finish in 10 minutes—then stop and check in."
    return {"micro_action": micro}


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {
            "score_risk_window": ToolSpec(
                name="score_risk_window",
                description="Compute crash-window risk score using rules + trained ML model.",
                handler=_score_risk_window,
            ),
            "get_recent_pattern": ToolSpec(
                name="get_recent_pattern",
                description="Summarize recent coarse category drift ratio (no raw URLs).",
                handler=_get_recent_pattern,
            ),
            "send_calm_nudge": ToolSpec(
                name="send_calm_nudge",
                description="Deliver a calm, tone-aware Mirror nudge (budget & cooldown gated).",
                handler=_send_calm_nudge,
                side_effect=True,
            ),
            "suggest_small_win": ToolSpec(
                name="suggest_small_win",
                description="Suggest a single tiny low-friction step or healthy stop.",
                handler=_suggest_small_win,
            ),
        }

    @property
    def allowed_names(self) -> frozenset[str]:
        return frozenset(self._tools.keys())

    def get(self, name: str) -> ToolSpec:
        return self._tools[name]

    def describe_for_llm(self) -> list[dict[str, str]]:
        return [{"name": t.name, "description": t.description} for t in self._tools.values()]
