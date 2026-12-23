"""Require explicit scope when creating a role."""

import sqlalchemy as sa
from alembic import op

revision = "c6d79f84e801"
down_revision = "7be4f164a0ea"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("roles", "scope", existing_type=sa.String(20), existing_nullable=False, server_default=None)


def downgrade() -> None:
    op.alter_column("roles", "scope", existing_type=sa.String(20), existing_nullable=False, server_default="platform")
