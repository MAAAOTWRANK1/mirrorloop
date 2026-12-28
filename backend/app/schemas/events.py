"""Privacy-strict telemetry schemas.

Any unknown field (e.g. raw URL, page title, search query, message content) is
actively rejected via `ConfigDict(extra="forbid")`.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

DeviceType = Literal["android", "desktop_chrome"]
AppCategory = Literal["coding", "study", "browser", "social", "video", "chat", "other"]
MoodTap = Literal["bored", "stuck", "tired", "lonely", "focused"]
EventTag = Literal["urge", "slip_reset", "small_win_done"]
MirrorTone = Literal["gentle", "data"]


class TelemetryEventIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    device_type: DeviceType
    ts_bucket: datetime
    app_category: AppCategory
    switch_count: int = Field(0, ge=0, le=500)
    duration_sec: int = Field(0, ge=0, le=3600)
    is_night: bool = False
    is_incognito_session: bool = False
    mood_tap: MoodTap | None = None
    event_tag: EventTag | None = None


class TelemetryBatchIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    events: list[TelemetryEventIn] = Field(..., min_length=1, max_length=500)


class MirrorCheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hour_local: int = Field(..., ge=0, le=23)
    recent_switches_10m: int = Field(0, ge=0, le=300)
    recent_incognito_flag: bool = False
    mood_tap: MoodTap | None = None
    active_focus_minutes_today: int = Field(0, ge=0, le=1440)
    alerts_sent_today: int = Field(0, ge=0, le=50)
    minutes_since_last_alert: int | None = Field(None, ge=0)
    tone: MirrorTone = "gentle"


class MirrorCheckResponse(BaseModel):
    risk_score: float
    risk_level: Literal["low", "elevated", "high"]
    tone: MirrorTone
    should_nudge: bool
    suppressed_reason: str | None = None
    top_triggers: list[str]
    mirror_message: str
    suggested_micro_action: str


class TelemetrySummaryResponse(BaseModel):
    total_events: int
    total_switches: int
    total_duration_minutes: float
    night_event_ratio: float
    incognito_event_count: int
    small_wins_count: int
    slip_resets_count: int
    top_moods: dict[str, int]
    category_minutes: dict[str, float]
