from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Text, UniqueConstraint, true
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import conv

from app.db.models.base import Base


class Project(Base):
    __tablename__ = "projects"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_projects_organization_id_id"),
        CheckConstraint("length(btrim(name)) > 0", name=conv("ck_projects_name")),
        CheckConstraint("deleted_at IS NULL OR NOT active", name=conv("ck_projects_lifecycle")),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id", ondelete="RESTRICT"))
    name: Mapped[str] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(server_default=true())
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
