"""Prometheus exposition endpoint (`/metrics`)."""

from fastapi import APIRouter
from fastapi.responses import PlainTextResponse

from app.core.telemetry import METRICS

router = APIRouter(tags=["observability"])


@router.get("/metrics", response_class=PlainTextResponse)
async def prometheus_metrics() -> PlainTextResponse:
    return PlainTextResponse(
        content=METRICS.render_prometheus(),
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )
