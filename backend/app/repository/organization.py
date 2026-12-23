from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import and_, insert, or_, select

from app.constants import RoleScope
from app.db.models.organization import Organization
from app.db.models.project import Project
from app.db.models.role import Role
from app.db.models.role_assignment import RoleAssignment
from app.repository.base import BaseRepository


class OrganizationRepository(BaseRepository[Organization]):
    model = Organization

    async def create_organization(self, *, name: str) -> Organization:
        statement = insert(Organization).values(name=name).returning(Organization)
        return (await self.session.execute(statement)).scalar_one()

    async def list_visible(self, *, user_id: UUID) -> Sequence[Organization]:
        has_assignment = (
            select(RoleAssignment.id)
            .join(Role, Role.id == RoleAssignment.role_id)
            .outerjoin(
                Project,
                and_(
                    Project.id == RoleAssignment.project_id, Project.organization_id == RoleAssignment.organization_id
                ),
            )
            .where(
                RoleAssignment.user_id == user_id,
                RoleAssignment.organization_id == Organization.id,
                or_(
                    and_(Role.scope == RoleScope.ORGANIZATION, RoleAssignment.project_id.is_(None)),
                    and_(Role.scope == RoleScope.PROJECT, Project.active.is_(True), Project.deleted_at.is_(None)),
                ),
            )
            .exists()
        )
        statement = (
            select(Organization)
            .where(Organization.active.is_(True), Organization.deleted_at.is_(None), has_assignment)
            .order_by(Organization.name, Organization.id)
        )
        return (await self.session.scalars(statement)).all()
