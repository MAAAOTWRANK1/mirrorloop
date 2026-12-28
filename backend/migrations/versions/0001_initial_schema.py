"""Initial MirrorLoop PostgreSQL schema (privacy-strict telemetry, alerts, small wins).

Revision ID: 0001_initial_schema
Revises: None
Create Date: 2026-12-29
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "telemetry_events",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True, nullable=False),
        sa.Column("device_type", sa.String(length=24), nullable=False),
        sa.Column("ts_bucket", sa.DateTime(timezone=True), nullable=False),
        sa.Column("app_category", sa.String(length=24), nullable=False),
        sa.Column("switch_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duration_sec", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_night", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_incognito_session", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("mood_tap", sa.String(length=24), nullable=True),
        sa.Column("event_tag", sa.String(length=24), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_telemetry_ts_category", "telemetry_events", ["ts_bucket", "app_category"])
    op.create_index("ix_telemetry_device_ts", "telemetry_events", ["device_type", "ts_bucket"])

    op.create_table(
        "mirror_alerts",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True, nullable=False),
        sa.Column("ts_sent", sa.DateTime(timezone=True), nullable=False),
        sa.Column("risk_score", sa.Float(), nullable=False),
        sa.Column("top_trigger", sa.String(length=64), nullable=False),
        sa.Column("message", sa.String(length=280), nullable=False),
    )

    op.create_table(
        "small_wins",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True, nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("completed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("small_wins")
    op.drop_table("mirror_alerts")
    op.drop_index("ix_telemetry_device_ts", table_name="telemetry_events")
    op.drop_index("ix_telemetry_ts_category", table_name="telemetry_events")
    op.drop_table("telemetry_events")
