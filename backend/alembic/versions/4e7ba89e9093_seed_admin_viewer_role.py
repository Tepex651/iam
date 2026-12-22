"""Seed IAM administrative permissions and the read-only administrator role."""

from alembic import op

revision = "4e7ba89e9093"
down_revision = "39d2575f9d0a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        INSERT INTO roles (name, description)
        VALUES ('admin_viewer', 'Read the IAM administration sections')
    """)
    op.execute("""
        INSERT INTO permissions (resource, action, description)
        VALUES
            ('user', 'set_active', 'Enable and disable IAM user accounts'),
            ('role', 'read', 'Read IAM roles'),
            ('permission', 'read', 'Read the IAM permissions catalog'),
            ('identity_provider', 'read', 'Read identity providers and their configuration'),
            ('identity_provider', 'write', 'Manage identity providers and their configuration'),
            ('access', 'manage', 'Manage IAM roles, assignments and permission codes')
        ON CONFLICT (resource, action) DO NOTHING
    """)
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM role_permissions
                JOIN roles ON roles.id = role_permissions.role_id
                JOIN permissions ON permissions.id = role_permissions.permission_id
                WHERE roles.name <> 'admin' AND (permissions.resource, permissions.action) IN (
                    ('user', 'set_active'), ('role', 'read'), ('permission', 'read'),
                    ('identity_provider', 'read'), ('identity_provider', 'write'), ('access', 'manage')
                )
            ) THEN
                RAISE EXCEPTION 'Review existing role grants for the new IAM administrative permission codes';
            END IF;
        END $$;
    """)
    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT roles.id, permissions.id
        FROM roles
        CROSS JOIN permissions
        WHERE (
            roles.name IN ('admin', 'admin_viewer') AND permissions.action = 'read'
            AND permissions.resource IN ('application', 'user', 'role', 'permission', 'identity_provider')
        ) OR (
            roles.name = 'admin' AND (permissions.resource, permissions.action) IN (
                ('application', 'write'), ('user', 'set_active'),
                ('identity_provider', 'write'), ('access', 'manage')
            )
        )
        ON CONFLICT (role_id, permission_id) DO NOTHING
    """)


def downgrade() -> None:
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM users
                JOIN roles ON roles.id = users.role_id
                WHERE roles.name = 'admin_viewer'
            ) THEN
                RAISE EXCEPTION 'Reassign users with the admin_viewer role before downgrading';
            END IF;
        END $$;
    """)
    op.execute("""
        DELETE FROM role_permissions
        WHERE role_id = (SELECT id FROM roles WHERE name = 'admin_viewer')
    """)
    op.execute("DELETE FROM roles WHERE name = 'admin_viewer'")
    # Keep the other catalog entries and grants, which can predate this revision.
