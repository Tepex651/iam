"""Seed the project read permission and viewer role."""

from alembic import op

revision = "a42db8c9f301"
down_revision = "c6d79f84e801"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        UPDATE roles
        SET name = 'viewer'
        WHERE scope = 'project' AND name = 'project_viewer'
    """)
    op.execute("""
        INSERT INTO permissions (resource, action, description)
        VALUES ('project', 'read', 'Read a project within its assigned scope')
        ON CONFLICT (resource, action) DO NOTHING
    """)
    op.execute("""
        INSERT INTO roles (name, description, scope)
        VALUES ('viewer', 'Read an assigned project', 'project')
        ON CONFLICT (scope, name) DO NOTHING
    """)
    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT roles.id, permissions.id
        FROM roles CROSS JOIN permissions
        WHERE roles.name = 'viewer' AND roles.scope = 'project'
          AND permissions.resource = 'project' AND permissions.action = 'read'
        ON CONFLICT DO NOTHING
    """)


def downgrade() -> None:
    op.execute("""
        DELETE FROM role_assignments
        WHERE role_id = (SELECT id FROM roles WHERE scope = 'project' AND name = 'viewer')
    """)
    op.execute("""
        DELETE FROM role_permissions
        WHERE role_id = (SELECT id FROM roles WHERE scope = 'project' AND name = 'viewer')
    """)
    op.execute("DELETE FROM roles WHERE scope = 'project' AND name = 'viewer'")
    # The permission can predate this revision or be referenced by other roles.
