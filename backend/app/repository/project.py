from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import Select, func, select, true
from sqlalchemy.orm import aliased

from app.constants import PROJECT_READ, RoleScope
from app.db.models.associations import role_permissions
from app.db.models.organization import Organization
from app.db.models.permission import Permission
from app.db.models.project import Project
from app.db.models.role import Role
from app.db.models.role_assignment import RoleAssignment
from app.repository.base import BaseRepository


class ProjectRepository(BaseRepository[Project]):
    model = Project

    async def get_with_organization(self, project_id: UUID) -> tuple[Project, Organization | None] | None:
        statement = (
            select(Project, Organization)
            .outerjoin(Organization, Organization.id == Project.organization_id)
            .where(Project.id == project_id)
        )
        return (await self.session.execute(statement)).tuples().one_or_none()

    @staticmethod
    def _readable_projects(user_id: UUID, organization_id: UUID) -> Select[tuple[Project]]:
        resource, action = PROJECT_READ.split(":")
        has_project_grant = (
            select(RoleAssignment.id)
            .join(Role, Role.id == RoleAssignment.role_id)
            .join(role_permissions, role_permissions.c.role_id == Role.id)
            .join(Permission, Permission.id == role_permissions.c.permission_id)
            .where(
                RoleAssignment.organization_id == Project.organization_id,
                RoleAssignment.project_id == Project.id,
                RoleAssignment.user_id == user_id,
                Role.scope == RoleScope.PROJECT,
                Permission.resource == resource,
                Permission.action == action,
            )
            .exists()
        )
        return (
            select(Project)
            .join(Organization, Organization.id == Project.organization_id)
            .where(
                Project.organization_id == organization_id,
                Project.active.is_(True),
                Project.deleted_at.is_(None),
                Organization.active.is_(True),
                Organization.deleted_at.is_(None),
                has_project_grant,
            )
        )

    async def get_readable(self, *, user_id: UUID, organization_id: UUID, project_id: UUID) -> Project | None:
        return await self.session.scalar(
            self._readable_projects(user_id, organization_id).where(Project.id == project_id)
        )

    async def list_readable(
        self, *, user_id: UUID, organization_id: UUID, limit: int, offset: int
    ) -> tuple[Sequence[Project], int]:
        readable = self._readable_projects(user_id, organization_id).cte()
        page = select(readable).order_by(readable.c.name, readable.c.id).limit(limit).offset(offset).subquery()
        total = select(func.count().label("count")).select_from(readable).subquery()
        project = aliased(Project, page)
        # The count row is retained even when the requested page is empty.
        statement = (
            select(project, total.c.count).select_from(total.outerjoin(page, true())).order_by(project.name, project.id)
        )
        rows = (await self.session.execute(statement)).tuples().all()
        return [item for item, _ in rows if item is not None], rows[0][1]
