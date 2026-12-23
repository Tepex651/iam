from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.schema import conv

from app.db.models.associations import role_permissions
from app.db.models.base import Base

if TYPE_CHECKING:
    from .permission import Permission


class Role(Base):
    __tablename__ = "roles"

    __table_args__ = (
        CheckConstraint("scope IN ('platform', 'organization', 'project')", name=conv("ck_roles_scope")),
        UniqueConstraint("scope", "name", name="uq_roles_scope_name"),
    )

    scope: Mapped[str] = mapped_column(String(20))
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50))
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)

    permissions: Mapped[set["Permission"]] = relationship(secondary=role_permissions, lazy="selectin")
