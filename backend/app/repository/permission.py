from collections.abc import Sequence

from sqlalchemy import select, tuple_
from sqlalchemy.dialects.postgresql import insert

from app.db.models.permission import Permission
from app.repository.base import BaseRepository


class PermissionRepository(BaseRepository[Permission]):
    model = Permission

    async def list_resources(self) -> Sequence[str]:
        return (await self.session.scalars(select(Permission.resource).distinct().order_by(Permission.resource))).all()

    async def create_permission(
        self, *, resource: str, action: str, description: str | None = None
    ) -> Permission | None:
        stmt = insert(Permission).values(resource=resource, action=action, description=description)
        stmt = stmt.on_conflict_do_nothing(index_elements=["resource", "action"])
        stmt = stmt.returning(Permission)

        result = await self.session.execute(stmt)

        return result.scalar_one_or_none()

    async def list_permissions(
        self,
        *,
        limit: int,
        offset: int,
        sort_by: str,
        sort_order: str,
        search: str | None = None,
        resource: str | None = None,
        action: str | None = None,
    ) -> tuple[Sequence[Permission], int]:
        filters = []
        if search:
            filters.append((Permission.resource + ":" + Permission.action).icontains(search, autoescape=True))
        if resource is not None:
            filters.append(Permission.resource == resource)
        if action is not None:
            filters.append(Permission.action == action)
        return await self.list(
            limit=limit,
            offset=offset,
            sort_by=sort_by,
            sort_order=sort_order,
            filters=tuple(filters),
            tie_breaker="id",
        )

    async def get_by_resource_action(self, resource: str, action: str) -> Permission | None:
        stmt = select(Permission).where(Permission.resource == resource, Permission.action == action)

        result = await self.session.execute(stmt)

        return result.scalar_one_or_none()

    async def list_by_resource_action(self, resource_actions: list[tuple[str, str]]) -> Sequence[Permission]:
        stmt = select(Permission).where(tuple_(Permission.resource, Permission.action).in_(resource_actions))

        result = await self.session.execute(stmt)

        return result.scalars().all()
