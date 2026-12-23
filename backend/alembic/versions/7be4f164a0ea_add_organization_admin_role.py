"""Allow scoped role names and seed the organization administrator role."""

from alembic import op

revision = "7be4f164a0ea"
down_revision = "0f8aa9a0d826"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("uq_roles_name", "roles", type_="unique")
    op.create_unique_constraint("uq_roles_scope_name", "roles", ["scope", "name"])
    op.execute("""
        INSERT INTO roles (scope, name, description)
        VALUES ('organization', 'admin', 'Administrator of an IAM organization')
    """)


def downgrade() -> None:
    op.execute("DELETE FROM roles WHERE scope = 'organization' AND name = 'admin'")
    op.drop_constraint("uq_roles_scope_name", "roles", type_="unique")
    op.create_unique_constraint("uq_roles_name", "roles", ["name"])
