from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, Text, true
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import conv

from app.db.models.base import Base


class Organization(Base):
    __tablename__ = "organizations"
    __table_args__ = (
        CheckConstraint("length(btrim(name)) > 0", name=conv("ck_organizations_name")),
        CheckConstraint("deleted_at IS NULL OR NOT active", name=conv("ck_organizations_lifecycle")),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(server_default=true())
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
