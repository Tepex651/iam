"""Add the application registry and its initial permissions."""

import sqlalchemy as sa
from alembic import op

revision = "8f52d2125b82"
down_revision = "af5ef5ee91aa"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "applications",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("secret_hash", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("octet_length(secret_hash) = 32", name=op.f("ck_applications_secret_hash_length")),
    )
    op.execute("""
        INSERT INTO permissions (resource, action, description)
        VALUES
            ('application', 'read', 'Read application registrations'),
            ('application', 'write', 'Manage application registrations and rotate client secrets')
    """)


def downgrade() -> None:
    op.execute("""
        DELETE FROM role_permissions
        WHERE permission_id IN (
            SELECT id FROM permissions WHERE resource = 'application' AND action IN ('read', 'write')
        )
    """)
    op.execute("DELETE FROM permissions WHERE resource = 'application' AND action IN ('read', 'write')")
    op.drop_table("applications")
