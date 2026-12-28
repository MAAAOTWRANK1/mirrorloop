"""SQLAlchemy 2.0 privacy-safe telemetry and Small-Win models."""

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, Float, Index, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utc_now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class TelemetryEvent(Base):
    __tablename__ = "telemetry_events"
    __table_args__ = (
        Index("ix_telemetry_ts_category", "ts_bucket", "app_category"),
        Index("ix_telemetry_device_ts", "device_type", "ts_bucket"),
    )

    id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid4())
    )
    device_type: Mapped[str] = mapped_column(String(24), nullable=False)
    ts_bucket: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    app_category: Mapped[str] = mapped_column(String(24), nullable=False)
    switch_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_sec: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_night: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_incognito_session: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    mood_tap: Mapped[str | None] = mapped_column(String(24), nullable=True)
    event_tag: Mapped[str | None] = mapped_column(String(24), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class MirrorAlert(Base):
    __tablename__ = "mirror_alerts"

    id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid4())
    )
    ts_sent: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    risk_score: Mapped[float] = mapped_column(Float, nullable=False)
    top_trigger: Mapped[str] = mapped_column(String(64), nullable=False)
    message: Mapped[str] = mapped_column(String(280), nullable=False)


class SmallWin(Base):
    __tablename__ = "small_wins"

    id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid4())
    )
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
