"""Interpretable Calm Mirror baseline engine (replaced/augmented by LightGBM in Week 7)."""

from __future__ import annotations

from collections import Counter

from app.schemas.events import (
    MirrorCheckRequest,
    MirrorCheckResponse,
    TelemetryEventIn,
    TelemetrySummaryResponse,
)

RISK_MOODS = {"bored", "stuck", "tired", "lonely"}


def evaluate_mirror_risk(
    req: MirrorCheckRequest,
    cooldown_minutes: int = 45,
    max_alerts_per_day: int = 4,
) -> MirrorCheckResponse:
    score = 0.05
    triggers: list[tuple[float, str]] = []

    if req.hour_local >= 23 or req.hour_local <= 5:
        score += 0.25
        triggers.append((0.25, "late_night_window"))
    elif req.hour_local in (6, 7):
        score += 0.10
        triggers.append((0.10, "morning_drift_window"))

    if req.recent_switches_10m >= 8:
        score += 0.30
        triggers.append((0.30, "rapid_app_switching"))
    elif req.recent_switches_10m >= 5:
        score += 0.15
        triggers.append((0.15, "moderate_app_switching"))

    if req.recent_incognito_flag:
        score += 0.25
        triggers.append((0.25, "incognito_session_signal"))

    if req.mood_tap in RISK_MOODS:
        score += 0.20
        triggers.append((0.20, f"mood_{req.mood_tap}"))

    if req.active_focus_minutes_today >= 300:
        score += 0.15
        triggers.append((0.15, "high_fatigue_burnout_zone"))

    score = round(min(1.0, score), 3)
    triggers.sort(key=lambda item: item[0], reverse=True)
    top_triggers = [label for _, label in triggers[:3]]

    if score >= 0.65:
        level = "high"
    elif score >= 0.35:
        level = "elevated"
    else:
        level = "low"

    suppressed_reason: str | None = None
    should_nudge = level in ("elevated", "high")

    if should_nudge and req.alerts_sent_today >= max_alerts_per_day:
        should_nudge = False
        suppressed_reason = "daily_alert_cap_reached"
    elif (
        should_nudge
        and req.minutes_since_last_alert is not None
        and req.minutes_since_last_alert < cooldown_minutes
    ):
        should_nudge = False
        suppressed_reason = "cooldown_active"

    if req.tone == "data":
        triggers_str = ", ".join(top_triggers) if top_triggers else "none"
        mirror_message = (
            f"{req.hour_local:02d}:00 · switches_10m={req.recent_switches_10m} · "
            f"risk={score:.2f} ({level}). Top signals: {triggers_str}."
        )
        if level == "high":
            suggested = "action=pause_120s | reset_context=true | threshold=0.65"
        elif level == "elevated":
            suggested = "action=break_60s | single_task_cap=1"
        else:
            suggested = "action=maintain_pace | protect_break=true"
    elif level == "high":
        if "high_fatigue_burnout_zone" in top_triggers or "late_night_window" in top_triggers:
            mirror_message = (
                f"Hey — it's {req.hour_local:02d}:00 and you've switched apps "
                f"{req.recent_switches_10m}x in 10 minutes. Historically this is a crash window."
            )
            suggested = "Put the phone face-down for 2 minutes, drink water, or call it a night."
        else:
            mirror_message = (
                f"Gentle check-in: {req.recent_switches_10m} quick switches right now "
                "looks like an urge/avoidance loop—no judgment, just data."
            )
            suggested = "Take 3 slow breaths, then pick one tiny 2-minute step or step away."
    elif level == "elevated":
        mirror_message = (
            "Heads up: mild drift pattern detected. Catching it early saves energy later."
        )
        suggested = "Stand up for 60 seconds, then return to just one small task."
    else:
        mirror_message = "Patterns look steady right now. Keep a calm, sustainable pace."
        suggested = "Protect your next break so you stay fresh."

    return MirrorCheckResponse(
        risk_score=score,
        risk_level=level,
        tone=req.tone,
        should_nudge=should_nudge,
        suppressed_reason=suppressed_reason,
        top_triggers=top_triggers,
        mirror_message=mirror_message,
        suggested_micro_action=suggested,
    )


def summarize_events(events: list[TelemetryEventIn]) -> TelemetrySummaryResponse:
    total = len(events)
    if total == 0:
        return TelemetrySummaryResponse(
            total_events=0,
            total_switches=0,
            total_duration_minutes=0.0,
            night_event_ratio=0.0,
            incognito_event_count=0,
            small_wins_count=0,
            slip_resets_count=0,
            top_moods={},
            category_minutes={},
        )

    mood_counter: Counter[str] = Counter()
    cat_seconds: Counter[str] = Counter()
    night_count = 0
    incognito_count = 0
    small_wins = 0
    slip_resets = 0
    total_switches = 0
    total_sec = 0

    for ev in events:
        total_switches += ev.switch_count
        total_sec += ev.duration_sec
        cat_seconds[ev.app_category] += ev.duration_sec
        if ev.is_night:
            night_count += 1
        if ev.is_incognito_session:
            incognito_count += 1
        if ev.mood_tap:
            mood_counter[ev.mood_tap] += 1
        if ev.event_tag == "small_win_done":
            small_wins += 1
        if ev.event_tag == "slip_reset":
            slip_resets += 1

    return TelemetrySummaryResponse(
        total_events=total,
        total_switches=total_switches,
        total_duration_minutes=round(total_sec / 60.0, 2),
        night_event_ratio=round(night_count / total, 4),
        incognito_event_count=incognito_count,
        small_wins_count=small_wins,
        slip_resets_count=slip_resets,
        top_moods=dict(mood_counter.most_common()),
        category_minutes={k: round(v / 60.0, 2) for k, v in cat_seconds.most_common()},
    )
