from collections.abc import Sequence

from app.constants import PROJECT_VIEWER, Roles, RoleScope
from app.db.models.role import Role
from app.exceptions.access_management import (
    ManagedRoleNotFound,
    RoleAlreadyExists,
    SystemRoleReadOnly,
    UnknownRolePermissions,
)
from app.repository.role import RoleRepository
from app.service.permission_service import PermissionService


class RoleService:
    def __init__(self, role_repository: RoleRepository, permission_service: PermissionService) -> None:
        self.role_repository = role_repository
        self.permission_service = permission_service

    async def _resolve_permission_ids(self, codes: set[str]) -> set[int]:
        if not codes:
            return set()
        permissions = await self.permission_service.list_by_codes(codes)
        if missing := codes.difference(permission.code for permission in permissions):
            raise UnknownRolePermissions(f"Unknown permissions: {', '.join(sorted(missing))}")
        return {permission.id for permission in permissions}

    async def get(self, role_id: int, *, for_update: bool = False) -> Role:
        role = await self.role_repository.get_by_id(role_id, for_update=for_update)
        if role is None:
            raise ManagedRoleNotFound()
        return role

    async def create(self, name: str, description: str | None, permission_codes: set[str]) -> Role:
        if name in Roles:
            raise RoleAlreadyExists()
        permission_ids = await self._resolve_permission_ids(permission_codes)
        created = await self.role_repository.create_role(
            name=name, description=description, permission_ids=permission_ids
        )
        if created is None:
            raise RoleAlreadyExists()

        return created

    async def update(self, role_id: int, name: str, description: str | None, permission_codes: set[str]) -> Role:
        role = await self.get(role_id, for_update=True)
        if role.name in Roles or (role.scope == RoleScope.PROJECT and role.name == PROJECT_VIEWER):
            raise SystemRoleReadOnly("Built-in roles are read-only.")

        if name in Roles:
            raise RoleAlreadyExists()

        permission_ids = await self._resolve_permission_ids(permission_codes)
        updated = await self.role_repository.update_role(
            role_id, name=name, description=description, permission_ids=permission_ids
        )
        if updated is None:
            raise RoleAlreadyExists()
        return updated

    async def get_roles(
        self, limit: int, offset: int, sort_by: str, sort_order: str, *, search: str | None = None
    ) -> tuple[Sequence[Role], int]:
        return await self.role_repository.list_roles(
            limit=limit,
            offset=offset,
            sort_by=sort_by,
            sort_order=sort_order,
            search=search,
        )
