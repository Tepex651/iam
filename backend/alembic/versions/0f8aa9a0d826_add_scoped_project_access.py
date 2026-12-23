"""Add the tenant catalogue and scoped role assignments."""

import sqlalchemy as sa
from alembic import op

revision = "0f8aa9a0d826"
down_revision = "4e7ba89e9093"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("roles", sa.Column("scope", sa.String(20)))
    op.execute("UPDATE roles SET scope = 'platform' WHERE scope IS NULL")
    op.alter_column("roles", "scope", existing_type=sa.String(20), nullable=False, server_default="platform")
    op.create_check_constraint(op.f("ck_roles_scope"), "roles", "scope IN ('platform', 'organization', 'project')")

    op.create_table(
        "organizations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("length(btrim(name)) > 0", name=op.f("ck_organizations_name")),
        sa.CheckConstraint("deleted_at IS NULL OR NOT active", name=op.f("ck_organizations_lifecycle")),
    )
    op.create_table(
        "projects",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("organization_id", sa.Uuid(), sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("organization_id", "id", name="uq_projects_organization_id_id"),
        sa.CheckConstraint("length(btrim(name)) > 0", name=op.f("ck_projects_name")),
        sa.CheckConstraint("deleted_at IS NULL OR NOT active", name=op.f("ck_projects_lifecycle")),
    )
    op.create_table(
        "role_assignments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("role_id", sa.Integer(), sa.ForeignKey("roles.id"), nullable=False),
        sa.Column("organization_id", sa.Uuid(), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("project_id", sa.Uuid()),
        sa.ForeignKeyConstraint(
            ("organization_id", "project_id"),
            ("projects.organization_id", "projects.id"),
            name="fk_role_assignments_organization_project",
        ),
    )
    op.create_index(
        "uq_role_assignments_scope",
        "role_assignments",
        ["organization_id", "user_id", "project_id", "role_id"],
        unique=True,
        postgresql_nulls_not_distinct=True,
    )


def downgrade() -> None:
    op.drop_table("role_assignments")
    op.drop_table("projects")
    op.drop_table("organizations")
    op.drop_constraint(op.f("ck_roles_scope"), "roles", type_="check")
    op.drop_column("roles", "scope")
