"""Add hashed API key management.
Revision ID: b7e2a9c41d60
Revises: 3e9a7c1d5b82
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "b7e2a9c41d60"
down_revision = "3e9a7c1d5b82"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.create_table(
        "api_keys",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("key_prefix", sa.String(24), nullable=False),
        sa.Column("key_hash", sa.String(64), nullable=False),
        sa.Column("scopes", postgresql.ARRAY(sa.String(length=120)), nullable=False, server_default="{}"),
        sa.Column("store_ids", postgresql.ARRAY(sa.String(length=36)), nullable=False, server_default="{}"),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL", name="fk_api_keys_created_by_user_id_users"),
        sa.PrimaryKeyConstraint("id", name="pk_api_keys"),
        sa.UniqueConstraint("key_hash", name="uq_api_keys_key_hash"),
    )
    op.create_index("ix_api_keys_key_prefix", "api_keys", ["key_prefix"])
    op.create_index("ix_api_keys_created_by_user_id", "api_keys", ["created_by_user_id"])
    # Existing platform administrators receive the management permission.
    op.execute("""
        INSERT INTO permissions (id, key, description, created_at, updated_at)
        SELECT gen_random_uuid(), 'api_keys.manage', 'Create, rotate and revoke API keys', now(), now()
        WHERE NOT EXISTS (SELECT 1 FROM permissions WHERE key = 'api_keys.manage')
    """)
    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT rp.role_id, api_permission.id
        FROM role_permissions rp
        JOIN permissions team_permission ON team_permission.id = rp.permission_id
        CROSS JOIN permissions api_permission
        WHERE team_permission.key = 'team.manage'
          AND api_permission.key = 'api_keys.manage'
        ON CONFLICT DO NOTHING
    """)

def downgrade() -> None:
    op.execute("DELETE FROM role_permissions WHERE permission_id IN (SELECT id FROM permissions WHERE key = 'api_keys.manage')")
    op.execute("DELETE FROM permissions WHERE key = 'api_keys.manage'")
    op.drop_index("ix_api_keys_created_by_user_id", table_name="api_keys")
    op.drop_index("ix_api_keys_key_prefix", table_name="api_keys")
    op.drop_table("api_keys")
