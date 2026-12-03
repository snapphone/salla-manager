"""Add creation timestamps to audit logs.

Revision ID: 4c2f9a81d6b3
Revises: 9b8c2d41a7f0
"""
from alembic import op
import sqlalchemy as sa

revision = "4c2f9a81d6b3"
down_revision = "9b8c2d41a7f0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "audit_logs",
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_audit_logs_created_at", table_name="audit_logs")
    op.drop_column("audit_logs", "created_at")
