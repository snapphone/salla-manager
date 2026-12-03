"""Add durable store-scoped synchronization jobs and logs.

Revision ID: 5d8c2a91f6b4
Revises: 3e9a7c1d5b82
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "5d8c2a91f6b4"
down_revision = "3e9a7c1d5b82"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("inventory", sa.Column("is_unlimited", sa.Boolean(), server_default=sa.text("false"), nullable=False))
    op.add_column(
        "store_connections",
        sa.Column("granted_scopes", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
    )
    op.create_unique_constraint(
        "uq_order_items_store_order_salla_item",
        "order_items",
        ["store_id", "order_id", "salla_item_id"],
    )

    op.create_table(
        "sync_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("store_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("stores.id", ondelete="CASCADE"), nullable=False),
        sa.Column("job_type", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="queued", nullable=False),
        sa.Column("requested_by_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("max_attempts", sa.Integer(), server_default="5", nullable=False),
        sa.Column("records_processed", sa.Integer(), server_default="0", nullable=False),
        sa.Column("dedupe_key", sa.String(length=180), nullable=True),
        sa.Column("cursor", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("store_id", "id", name="uq_sync_jobs_store_id_id"),
        sa.UniqueConstraint("dedupe_key", name="uq_sync_jobs_dedupe_key"),
    )
    op.create_index("ix_sync_jobs_store_id", "sync_jobs", ["store_id"])
    op.create_index("ix_sync_jobs_status", "sync_jobs", ["status"])
    op.create_index("ix_sync_jobs_scheduled_at", "sync_jobs", ["scheduled_at"])
    op.create_index("ix_sync_jobs_created_at", "sync_jobs", ["created_at"])

    op.create_table(
        "sync_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("store_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("stores.id", ondelete="CASCADE"), nullable=False),
        sa.Column("job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("level", sa.String(length=20), server_default="info", nullable=False),
        sa.Column("message", sa.String(length=500), nullable=False),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["store_id", "job_id"], ["sync_jobs.store_id", "sync_jobs.id"], ondelete="CASCADE", name="fk_sync_logs_store_job"),
    )
    op.create_index("ix_sync_logs_store_id", "sync_logs", ["store_id"])
    op.create_index("ix_sync_logs_job_id", "sync_logs", ["job_id"])
    op.create_index("ix_sync_logs_created_at", "sync_logs", ["created_at"])


def downgrade() -> None:
    op.drop_column("store_connections", "granted_scopes")
    op.drop_constraint("uq_order_items_store_order_salla_item", "order_items", type_="unique")
    op.drop_column("inventory", "is_unlimited")
    op.drop_index("ix_sync_logs_created_at", table_name="sync_logs")
    op.drop_index("ix_sync_logs_job_id", table_name="sync_logs")
    op.drop_index("ix_sync_logs_store_id", table_name="sync_logs")
    op.drop_table("sync_logs")
    op.drop_index("ix_sync_jobs_created_at", table_name="sync_jobs")
    op.drop_index("ix_sync_jobs_scheduled_at", table_name="sync_jobs")
    op.drop_index("ix_sync_jobs_status", table_name="sync_jobs")
    op.drop_index("ix_sync_jobs_store_id", table_name="sync_jobs")
    op.drop_table("sync_jobs")
