from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError

from app.db.models.role import Role
from app.repository.base import BaseRepository


class RoleRepository(BaseRepository[Role]):
    model = Role

    async def create_role(self, *, name: str, description: str | None = None) -> Role | None:
        stmt = insert(Role).values(name=name, description=description)
        stmt = stmt.on_conflict_do_nothing(index_elements=["name"])
        stmt = stmt.returning(Role)

        result = await self.session.execute(stmt)

        return result.scalar_one_or_none()

    async def list_roles(
        self, *, limit: int, offset: int, sort_by: str, sort_order: str, search: str | None = None
    ) -> tuple[Sequence[Role], int]:
        filters = (Role.name.icontains(search, autoescape=True),) if search else ()
        return await self.list(limit=limit, offset=offset, sort_by=sort_by, sort_order=sort_order, filters=filters)

    async def list_existing_names(self, names: Sequence[str]) -> Sequence[str]:
        result = await self.session.scalars(select(Role.name).where(Role.name.in_(names)).order_by(Role.name))
        return result.all()

    async def get_by_name(self, name: str) -> Role | None:
        stmt = select(Role).where(Role.name == name)
        result = await self.session.execute(stmt)

        return result.scalar_one_or_none()

    async def get_by_id(self, id: int, *, for_update: bool = False) -> Role | None:
        stmt = select(Role).where(Role.id == id)
        if for_update:
            stmt = stmt.with_for_update().execution_options(populate_existing=True)
        result = await self.session.execute(stmt)

        return result.scalar_one_or_none()

    async def flush_update(self) -> bool:
        try:
            await self.session.flush()
        except IntegrityError as error:
            if getattr(error.orig, "sqlstate", None) != "23505":
                raise
            return False
        return True
