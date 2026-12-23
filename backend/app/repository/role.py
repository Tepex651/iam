from collections.abc import Sequence

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError

from app.constants import RoleScope
from app.db.models.role import Role
from app.repository.base import BaseRepository
from app.repository.role_permission import RolePermissionRepository


class RoleRepository(BaseRepository[Role]):
    model = Role

    async def create_role(self, *, name: str, description: str | None, permission_ids: set[int]) -> Role | None:
        stmt = insert(Role).values(name=name, description=description, scope=RoleScope.PLATFORM)
        stmt = stmt.on_conflict_do_nothing(index_elements=["scope", "name"])
        role_id = await self.session.scalar(stmt.returning(Role.id))
        if role_id is None:
            return None
        await RolePermissionRepository(self.session).grant_many(role_id, permission_ids)
        return await self.session.get(Role, role_id)

    async def update_role(
        self, role_id: int, *, name: str, description: str | None, permission_ids: set[int]
    ) -> Role | None:
        stmt = update(Role).where(Role.id == role_id).values(name=name, description=description).returning(Role.id)
        try:
            updated_id = await self.session.scalar(stmt)
        except IntegrityError as error:
            if getattr(error.orig, "sqlstate", None) != "23505":
                raise
            return None
        if updated_id is None:
            return None

        role_permissions = RolePermissionRepository(self.session)
        await role_permissions.revoke_all_from_role(updated_id)
        await role_permissions.grant_many(updated_id, permission_ids)
        return await self.session.get(Role, updated_id, populate_existing=True)

    async def list_roles(
        self, *, limit: int, offset: int, sort_by: str, sort_order: str, search: str | None = None
    ) -> tuple[Sequence[Role], int]:
        filters = (Role.name.icontains(search, autoescape=True),) if search else ()
        return await self.list(limit=limit, offset=offset, sort_by=sort_by, sort_order=sort_order, filters=filters)

    async def list_existing_names(self, names: Sequence[str], *, scope: RoleScope) -> Sequence[str]:
        statement = select(Role.name).where(Role.scope == scope, Role.name.in_(names)).order_by(Role.name)
        result = await self.session.scalars(statement)
        return result.all()

    async def get_by_name(self, name: str, *, scope: RoleScope) -> Role | None:
        return await self.session.scalar(select(Role).where(Role.scope == scope, Role.name == name))

    async def get_by_id(self, id: int, *, for_update: bool = False) -> Role | None:
        stmt = select(Role).where(Role.id == id)
        if for_update:
            stmt = stmt.with_for_update().execution_options(populate_existing=True)
        result = await self.session.execute(stmt)

        return result.scalar_one_or_none()
