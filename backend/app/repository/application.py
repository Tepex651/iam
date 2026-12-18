from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import defer

from app.db.models.application import Application
from app.repository.base import BaseRepository


class ApplicationRepository(BaseRepository[Application]):
    model = Application

    async def list_registrations(self, *, limit: int, offset: int) -> tuple[Sequence[Application], int]:
        statement = (
            select(Application)
            .options(defer(Application.secret_hash, raiseload=True))
            .order_by(Application.created_at.desc(), Application.id.desc())
            .limit(limit)
            .offset(offset)
        )
        rows = await self.session.scalars(statement)
        count = await self.session.scalar(select(func.count()).select_from(Application))
        return rows.all(), count or 0

    async def get_registration(self, client_id: UUID) -> Application | None:
        statement = (
            select(Application)
            .where(Application.id == client_id)
            .options(defer(Application.secret_hash, raiseload=True))
        )
        return await self.session.scalar(statement)
