from collections.abc import Sequence
from uuid import UUID

from app.constants import Roles, RoleScope
from app.db.models.organization import Organization
from app.exceptions.organization import OrganizationCreationUnavailable
from app.repository.organization import OrganizationRepository
from app.repository.role import RoleRepository
from app.repository.role_assignment import RoleAssignmentRepository


class OrganizationService:
    def __init__(
        self,
        organization_repository: OrganizationRepository,
        role_repository: RoleRepository,
        role_assignment_repository: RoleAssignmentRepository,
    ) -> None:
        self.organization_repository = organization_repository
        self.role_repository = role_repository
        self.role_assignment_repository = role_assignment_repository

    async def list_organizations(self, *, user_id: UUID) -> Sequence[Organization]:
        return await self.organization_repository.list_visible(user_id=user_id)

    async def create_organization(self, *, user_id: UUID, name: str) -> Organization:
        admin_role = await self.role_repository.get_by_name(Roles.ADMIN, scope=RoleScope.ORGANIZATION)
        if admin_role is None:
            raise OrganizationCreationUnavailable()

        # The request's database dependency commits both writes together.
        organization = await self.organization_repository.create_organization(name=name)
        await self.role_assignment_repository.assign_organization(
            user_id=user_id, role_id=admin_role.id, organization_id=organization.id
        )
        return organization
