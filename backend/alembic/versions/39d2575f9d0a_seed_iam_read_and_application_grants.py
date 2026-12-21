"""Grant explicit application and user read permissions to the admin role."""

from alembic import op

revision = "39d2575f9d0a"
down_revision = "8f52d2125b82"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        INSERT INTO permissions (resource, action, description)
        VALUES ('user', 'read', 'Read the IAM user list and user details')
        ON CONFLICT (resource, action) DO NOTHING
    """)
    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT roles.id, permissions.id
        FROM roles
        CROSS JOIN permissions
        WHERE roles.name = 'admin'
          AND (
              (permissions.resource = 'application' AND permissions.action IN ('read', 'write'))
              OR (permissions.resource = 'user' AND permissions.action = 'read')
          )
        ON CONFLICT (role_id, permission_id) DO NOTHING
    """)


def downgrade() -> None:
    # Keep grants on rollback because an administrator may have assigned them before this migration.
    pass
