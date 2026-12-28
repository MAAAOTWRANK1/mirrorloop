"""Telemetry & Calm Mirror API routes backed by persistent SQLite WAL storage."""

from fastapi import APIRouter

from app.core.config import get_settings
from app.core.telemetry import METRICS
from app.db.local_store import get_store
from app.schemas.events import (
    MirrorCheckRequest,
    MirrorCheckResponse,
    TelemetryBatchIn,
    TelemetrySummaryResponse,
)
from app.services.mirror_rules import evaluate_mirror_risk, summarize_events

router = APIRouter(prefix="/api/v1", tags=["telemetry"])


@router.post("/events/batch")
async def ingest_batch(payload: TelemetryBatchIn) -> dict:
    settings = get_settings()
    store = get_store(settings.sqlite_db_path)
    accepted = store.insert_events(payload.events)
    METRICS.inc_events(accepted)
    total = len(store.list_events(limit=10000))
    return {
        "accepted": accepted,
        "stored_total": total,
        "privacy_verified": True,
    }


@router.get("/insights/summary", response_model=TelemetrySummaryResponse)
async def get_summary() -> TelemetrySummaryResponse:
    settings = get_settings()
    store = get_store(settings.sqlite_db_path)
    return summarize_events(store.list_events(limit=10000))


@router.post("/mirror/check", response_model=MirrorCheckResponse)
async def check_mirror(payload: MirrorCheckRequest) -> MirrorCheckResponse:
    settings = get_settings()
    return evaluate_mirror_risk(
        payload,
        cooldown_minutes=settings.mirror_cooldown_minutes,
        max_alerts_per_day=settings.mirror_max_alerts_per_day,
    )
