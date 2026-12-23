from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.api.dependencies.auth import get_current_user
from app.api.dependencies.service import get_project_service
from app.api.v1.schemas.queries.project import ProjectListQuery
from app.api.v1.schemas.responses.project import ProjectListResponse, ProjectResponse
from app.db.models.user import User
from app.service.project_service import ProjectService

router = APIRouter(prefix="/v1/projects", tags=["project"])
CurrentUserDep = Annotated[User, Depends(get_current_user)]
ProjectServiceDep = Annotated[ProjectService, Depends(get_project_service)]


@router.get("")
async def list_projects(
    query: Annotated[ProjectListQuery, Query()], user: CurrentUserDep, service: ProjectServiceDep
) -> ProjectListResponse:
    projects, count = await service.list_projects(
        user_id=user.id, organization_id=query.organization_id, limit=query.limit, offset=query.offset
    )
    return ProjectListResponse(data=[ProjectResponse.model_validate(project) for project in projects], count=count)


@router.get("/{project_id}")
async def get_project(project_id: UUID, user: CurrentUserDep, service: ProjectServiceDep) -> ProjectResponse:
    return ProjectResponse.model_validate(await service.get_project(user_id=user.id, project_id=project_id))
