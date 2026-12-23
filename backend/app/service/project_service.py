from collections.abc import Sequence
from uuid import UUID

import structlog
from sqlalchemy.exc import DBAPIError, TimeoutError

from app.db.models.project import Project
from app.exceptions.project import ProjectCatalogueUnavailable, ProjectInactive, ProjectNotFound
from app.repository.project import ProjectRepository

logger = structlog.get_logger(__name__)


class ProjectService:
    def __init__(self, repository: ProjectRepository) -> None:
        self.repository = repository

    async def lookup_project(self, project_id: UUID) -> tuple[UUID, UUID]:
        """Return the project's ID and authoritative organization for an active target."""
        row = await self.repository.get_with_organization(project_id)
        if row is None:
            raise ProjectNotFound()
        project, organization = row
        if organization is None:
            logger.error("project_parent_missing", project_id=project_id)
            raise ProjectCatalogueUnavailable()
        if project.deleted_at is not None or organization.deleted_at is not None:
            raise ProjectNotFound()
        if not project.active or not organization.active:
            raise ProjectInactive()
        return project.id, organization.id

    async def get_project(self, *, user_id: UUID, project_id: UUID) -> Project:
        try:
            project_id, organization_id = await self.lookup_project(project_id)
            project = await self.repository.get_readable(
                user_id=user_id, organization_id=organization_id, project_id=project_id
            )
        except (DBAPIError, TimeoutError) as error:
            logger.warning("project_catalogue_query_failed", project_id=project_id, error_type=type(error).__name__)
            raise ProjectCatalogueUnavailable() from error
        if project is None:
            raise ProjectNotFound()
        return project

    async def list_projects(
        self, *, user_id: UUID, organization_id: UUID, limit: int, offset: int
    ) -> tuple[Sequence[Project], int]:
        try:
            return await self.repository.list_readable(
                user_id=user_id, organization_id=organization_id, limit=limit, offset=offset
            )
        except (DBAPIError, TimeoutError) as error:
            logger.warning(
                "project_catalogue_query_failed", organization_id=organization_id, error_type=type(error).__name__
            )
            raise ProjectCatalogueUnavailable() from error
