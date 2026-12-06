"""Add store-scoped marketing permissions."""
from alembic import op
import sqlalchemy as sa
revision = "c8f4a2d91e60"
down_revision = "b7e2a9c41d60"
branch_labels = None
depends_on = None
def upgrade() -> None:
    for key, description in {
        "marketing.read": "View Salla coupons and special offers",
        "marketing.manage": "Manage Salla coupons and special offers",
    }.items():
        op.execute(sa.text("""
            INSERT INTO permissions (id, key, description, created_at, updated_at)
            SELECT gen_random_uuid(), :key, :description, now(), now()
            WHERE NOT EXISTS (SELECT 1 FROM permissions WHERE key = :key)
        """).bindparams(key=key, description=description))
    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id
        FROM roles r
        CROSS JOIN permissions p
        WHERE r.name IN ('Admin', 'Store Manager')
          AND p.key IN ('marketing.read', 'marketing.manage')
        ON CONFLICT DO NOTHING
    """)
    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id
        FROM roles r CROSS JOIN permissions p
        WHERE r.name = 'Viewer' AND p.key = 'marketing.read'
        ON CONFLICT DO NOTHING
    """)
def downgrade() -> None:
    op.execute("DELETE FROM role_permissions WHERE permission_id IN (SELECT id FROM permissions WHERE key IN ('marketing.read', 'marketing.manage'))")
    op.execute("DELETE FROM permissions WHERE key IN ('marketing.read', 'marketing.manage')")
