from uuid import UUID

from sqlalchemy import insert

from app.db.models.role_assignment import RoleAssignment
from app.repository.base import BaseRepository


class RoleAssignmentRepository(BaseRepository[RoleAssignment]):
    model = RoleAssignment

    async def assign_organization(self, *, user_id: UUID, role_id: int, organization_id: UUID) -> None:
        await self.session.execute(
            insert(RoleAssignment).values(user_id=user_id, role_id=role_id, organization_id=organization_id)
        )
