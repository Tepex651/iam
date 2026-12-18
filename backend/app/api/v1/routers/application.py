from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Security, status

from app.api.dependencies.auth import require_permission
from app.api.dependencies.service import get_application_repository
from app.api.v1.schemas.queries.application import ApplicationListQuery
from app.api.v1.schemas.responses.application import (
    ApplicationDetailResponse,
    ApplicationListResponse,
    ApplicationResponse,
)
from app.repository.application import ApplicationRepository

router = APIRouter(
    prefix="/v1/applications", tags=["application"], dependencies=[Security(require_permission("application:read"))]
)
ApplicationRepositoryDep = Annotated[ApplicationRepository, Depends(get_application_repository)]


@router.get("")
async def list_applications(
    query: Annotated[ApplicationListQuery, Depends()], repository: ApplicationRepositoryDep
) -> ApplicationListResponse:
    applications, count = await repository.list_registrations(limit=query.limit, offset=query.offset)
    return ApplicationListResponse(data=[ApplicationResponse.model_validate(app) for app in applications], count=count)


@router.get("/{client_id}")
async def get_application(client_id: UUID, repository: ApplicationRepositoryDep) -> ApplicationDetailResponse:
    application = await repository.get_registration(client_id)
    if application is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    return ApplicationDetailResponse.model_validate(application)
