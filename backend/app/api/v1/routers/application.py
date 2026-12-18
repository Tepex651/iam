from hashlib import sha256
from secrets import token_urlsafe
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Body, Depends, HTTPException, Response, Security, status

from app.api.dependencies.auth import require_permission
from app.api.dependencies.service import get_application_repository
from app.api.v1.schemas.queries.application import ApplicationListQuery
from app.api.v1.schemas.requests.application import ApplicationUpdate, CreateApplicationRequest
from app.api.v1.schemas.responses.application import (
    ApplicationCreatedResponse,
    ApplicationDetailResponse,
    ApplicationListResponse,
    ApplicationResponse,
)
from app.repository.application import ApplicationRepository

router = APIRouter(prefix="/v1/applications", tags=["application"])
read_permission = Security(require_permission("application:read"))
write_permission = Security(require_permission("application:write"))
ApplicationRepositoryDep = Annotated[ApplicationRepository, Depends(get_application_repository)]


@router.get("", dependencies=[read_permission])
async def list_applications(
    query: Annotated[ApplicationListQuery, Depends()], repository: ApplicationRepositoryDep
) -> ApplicationListResponse:
    applications, count = await repository.list_registrations(limit=query.limit, offset=query.offset)
    return ApplicationListResponse(data=[ApplicationResponse.model_validate(app) for app in applications], count=count)


@router.get("/{client_id}", dependencies=[read_permission])
async def get_application(client_id: UUID, repository: ApplicationRepositoryDep) -> ApplicationDetailResponse:
    application = await repository.get_registration(client_id)
    if application is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    return ApplicationDetailResponse.model_validate(application)


@router.post("", status_code=status.HTTP_201_CREATED, dependencies=[write_permission])
async def create_application(
    body: CreateApplicationRequest, response: Response, repository: ApplicationRepositoryDep
) -> ApplicationCreatedResponse:
    client_secret = token_urlsafe(32)
    application = await repository.create_registration(
        name=body.client_name, enabled=body.enabled, secret_hash=sha256(client_secret.encode("ascii")).digest()
    )
    response.headers["Cache-Control"] = "no-store"
    return ApplicationCreatedResponse(
        client_id=application.id,
        client_name=application.name,
        enabled=application.enabled,
        created_at=application.created_at,
        client_secret=client_secret,
    )


@router.patch("/{client_id}", dependencies=[write_permission])
async def update_application(
    client_id: UUID, body: Annotated[ApplicationUpdate, Body(min_length=1)], repository: ApplicationRepositoryDep
) -> ApplicationDetailResponse:
    application = await repository.update_registration(
        client_id, name=body.get("client_name"), enabled=body.get("enabled")
    )
    if application is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    return ApplicationDetailResponse.model_validate(application)
