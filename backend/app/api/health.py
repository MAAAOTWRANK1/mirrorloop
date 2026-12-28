from fastapi import APIRouter

from app.core.config import get_settings
from app.db.pg_store import resolve_postgres_dsn

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check() -> dict:
    settings = get_settings()
    storage = "postgres" if resolve_postgres_dsn() else "sqlite_wal"
    return {
        "status": "ok",
        "service": settings.app_name,
        "env": settings.app_env,
        "demo_mode": settings.demo_mode,
        "privacy_mode": "strict_no_urls",
        "storage": storage,
    }
