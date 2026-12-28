"""Privacy lifecycle & Small-Win API routes (export JSON, right-to-wipe, Small Wins)."""

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from app.core.config import get_settings
from app.db.local_store import get_store

router = APIRouter(prefix="/api/v1/account", tags=["privacy-account"])


class SmallWinCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=2, max_length=120)
    completed: bool = False


@router.get("/export")
async def export_data() -> dict:
    settings = get_settings()
    return get_store(settings.sqlite_db_path).export_all()


@router.delete("/data")
async def wipe_data() -> dict:
    settings = get_settings()
    deleted = get_store(settings.sqlite_db_path).wipe_all()
    return {"wiped": True, **deleted}


@router.get("/small-wins")
async def list_small_wins(limit: int = 30) -> dict:
    settings = get_settings()
    items = get_store(settings.sqlite_db_path).list_small_wins(limit=limit)
    return {"count": len(items), "small_wins": items}


@router.post("/small-wins")
async def create_small_win(payload: SmallWinCreate) -> dict:
    settings = get_settings()
    return get_store(settings.sqlite_db_path).add_small_win(
        title=payload.title,
        completed=payload.completed,
    )
