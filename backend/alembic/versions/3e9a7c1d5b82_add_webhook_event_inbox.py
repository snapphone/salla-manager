"""Add durable idempotent Salla webhook inbox.

Revision ID: 3e9a7c1d5b82
Revises: 6a3d8f21c5b7
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "3e9a7c1d5b82"
down_revision = "6a3d8f21c5b7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "webhook_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("store_id", sa.Uuid(), nullable=True),
        sa.Column("merchant_id", sa.String(100), nullable=False),
        sa.Column("event_name", sa.String(120), nullable=False),
        sa.Column("event_key", sa.String(64), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(30), server_default="received", nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["store_id"], ["stores.id"], ondelete="SET NULL", name="fk_webhook_events_store_id_stores"),
        sa.PrimaryKeyConstraint("id", name="pk_webhook_events"),
        sa.UniqueConstraint("event_key", name="uq_webhook_events_event_key"),
    )
    op.create_index("ix_webhook_events_store_id", "webhook_events", ["store_id"])
    op.create_index("ix_webhook_events_merchant_id", "webhook_events", ["merchant_id"])
    op.create_index("ix_webhook_events_event_name", "webhook_events", ["event_name"])
    op.create_index("ix_webhook_events_received_at", "webhook_events", ["received_at"])


def downgrade() -> None:
    op.drop_index("ix_webhook_events_received_at", table_name="webhook_events")
    op.drop_index("ix_webhook_events_event_name", table_name="webhook_events")
    op.drop_index("ix_webhook_events_merchant_id", table_name="webhook_events")
    op.drop_index("ix_webhook_events_store_id", table_name="webhook_events")
    op.drop_table("webhook_events")
