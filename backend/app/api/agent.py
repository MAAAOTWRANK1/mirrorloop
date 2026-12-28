"""FastAPI routes exposing the MirrorLoop AI Agent Harness, traces, and preset scenarios."""

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from app.core.config import get_settings
from app.core.telemetry import METRICS
from app.db.local_store import get_store
from app.harness.contracts import AgentState, HarnessBudget, Tone
from app.harness.runner import AgentHarness
from app.harness.scenarios import generate_preset_scenarios
from app.schemas.events import AppCategory, MoodTap

router = APIRouter(prefix="/api/v1/agent", tags=["agent-harness"])


def _build_harness() -> AgentHarness:
    settings = get_settings()
    return AgentHarness(
        budget=HarnessBudget(
            max_steps=6,
            max_alerts_per_day=settings.mirror_max_alerts_per_day,
            cooldown_minutes=settings.mirror_cooldown_minutes,
            max_tool_calls=4,
        )
    )


class AgentRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hour_local: int = Field(..., ge=0, le=23)
    recent_switches_10m: int = Field(0, ge=0, le=300)
    recent_incognito_flag: bool = False
    mood_tap: MoodTap | None = None
    active_focus_minutes_today: int = Field(0, ge=0, le=1440)
    alerts_sent_today: int = Field(0, ge=0, le=50)
    minutes_since_last_alert: int | None = Field(None, ge=0)
    tone: Tone = "gentle"
    recent_categories: list[AppCategory] = Field(default_factory=list, max_length=20)


@router.post("/run")
async def run_agent(payload: AgentRunRequest) -> dict:
    settings = get_settings()
    state = AgentState(
        hour_local=payload.hour_local,
        recent_switches_10m=payload.recent_switches_10m,
        recent_incognito_flag=payload.recent_incognito_flag,
        mood_tap=payload.mood_tap,
        active_focus_minutes_today=payload.active_focus_minutes_today,
        alerts_sent_today=payload.alerts_sent_today,
        minutes_since_last_alert=payload.minutes_since_last_alert,
        tone=payload.tone,
        recent_categories=list(payload.recent_categories),
    )
    trace = _build_harness().run(state).to_dict()
    METRICS.inc_agent_run(int(trace["blocked_actions"]))
    get_store(settings.sqlite_db_path).save_trace(trace)
    return trace


@router.get("/traces")
async def list_traces(limit: int = 20) -> dict:
    settings = get_settings()
    items = get_store(settings.sqlite_db_path).list_traces(limit=limit)
    return {"count": len(items), "traces": items}


@router.get("/scenarios")
async def list_scenarios() -> dict:
    scenarios = generate_preset_scenarios()
    return {"count": len(scenarios), "scenarios": scenarios}
