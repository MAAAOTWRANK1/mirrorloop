import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.account import router as account_router
from app.api.agent import router as agent_router
from app.api.events import router as events_router
from app.api.health import router as health_router
from app.api.metrics import router as metrics_router
from app.core.config import get_settings
from app.core.security import SlidingWindowRateLimiter, api_key_valid, rate_limit_response
from app.core.telemetry import METRICS, log_structured_request


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=f"{settings.app_name} API",
        version="0.3.0",
        description=(
            "Privacy-First Behavioral Pattern, Burnout Intelligence & AI Agent Harness API"
        ),
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    limiter = SlidingWindowRateLimiter(max_requests=settings.mirror_rate_limit_per_min)

    @app.middleware("http")
    async def security_and_observability(request: Request, call_next):
        t0 = time.perf_counter()
        if request.url.path.startswith("/api/"):
            client_ip = request.client.host if request.client else "unknown"
            allowed, retry_after = limiter.check(client_ip)
            if not allowed:
                latency = (time.perf_counter() - t0) * 1000.0
                METRICS.record_request(429, latency, request.url.path)
                return rate_limit_response(retry_after)
            if not api_key_valid(request, settings.mirror_api_key):
                latency = (time.perf_counter() - t0) * 1000.0
                METRICS.record_request(401, latency, request.url.path)
                return JSONResponse(
                    status_code=401, content={"detail": "Invalid or missing X-API-Key"}
                )

        response = await call_next(request)
        latency = (time.perf_counter() - t0) * 1000.0
        METRICS.record_request(response.status_code, latency, request.url.path)
        log_structured_request(request.method, request.url.path, response.status_code, latency)
        response.headers["X-MirrorLoop-Privacy"] = "strict_no_urls"
        return response

    app.include_router(health_router)
    app.include_router(metrics_router)
    app.include_router(events_router)
    app.include_router(agent_router)
    app.include_router(account_router)
    return app


app = create_app()
