from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import func, insert, select, update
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

    async def get_registration(self, client_id: UUID, *, for_update: bool = False) -> Application | None:
        statement = (
            select(Application)
            .where(Application.id == client_id)
            .options(defer(Application.secret_hash, raiseload=True))
        )
        if for_update:
            statement = statement.with_for_update().execution_options(populate_existing=True)
        return await self.session.scalar(statement)

    async def create_registration(self, *, name: str, enabled: bool, secret_hash: bytes) -> Application:
        statement = (
            insert(Application).values(name=name, enabled=enabled, secret_hash=secret_hash).returning(Application)
        )
        return (await self.session.execute(statement)).scalar_one()

    async def update_registration(
        self, client_id: UUID, *, name: str | None, enabled: bool | None
    ) -> Application | None:
        application = await self.get_registration(client_id, for_update=True)
        if application is None:
            return None

        changes: dict[str, str | bool] = {}
        if name is not None and name != application.name:
            changes["name"] = name
        if enabled is not None and enabled != application.enabled:
            changes["enabled"] = enabled
        if not changes:
            return application

        statement = (
            update(Application)
            .where(Application.id == client_id)
            .values(**changes)
            .returning(Application)
            .options(defer(Application.secret_hash, raiseload=True))
            .execution_options(populate_existing=True)
        )
        return await self.session.scalar(statement)

    async def rotate_secret(self, client_id: UUID, *, secret_hash: bytes) -> datetime | None:
        statement = (
            update(Application)
            .where(Application.id == client_id)
            .values(secret_hash=secret_hash)
            .returning(Application.updated_at)
        )
        return await self.session.scalar(statement)
