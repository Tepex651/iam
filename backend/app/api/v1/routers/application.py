from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response, Security, status

from app.api.dependencies.auth import require_permission
from app.api.dependencies.service import get_application_service
from app.api.v1.schemas.queries.application import ApplicationListQuery
from app.api.v1.schemas.requests.application import ApplicationUpdate, CreateApplicationRequest
from app.api.v1.schemas.responses.application import (
    ApplicationCreatedResponse,
    ApplicationDetailResponse,
    ApplicationListResponse,
    ApplicationResponse,
    ApplicationSecretRotatedResponse,
)
from app.service.application_service import ApplicationService

router = APIRouter(prefix="/v1/applications", tags=["application"])
read_permission = Security(require_permission("application:read"))
write_permission = Security(require_permission("application:write"))
ApplicationServiceDep = Annotated[ApplicationService, Depends(get_application_service)]


@router.get("", dependencies=[read_permission])
async def list_applications(
    query: Annotated[ApplicationListQuery, Depends()], service: ApplicationServiceDep
) -> ApplicationListResponse:
    applications, count = await service.list_applications(limit=query.limit, offset=query.offset)
    return ApplicationListResponse(data=[ApplicationResponse.model_validate(app) for app in applications], count=count)


@router.get("/{client_id}", dependencies=[read_permission])
async def get_application(client_id: UUID, service: ApplicationServiceDep) -> ApplicationDetailResponse:
    application = await service.get_application(client_id)
    return ApplicationDetailResponse.model_validate(application)


@router.post("", status_code=status.HTTP_201_CREATED, dependencies=[write_permission])
async def create_application(
    body: CreateApplicationRequest, response: Response, service: ApplicationServiceDep
) -> ApplicationCreatedResponse:
    application, client_secret = await service.create_application(name=body.client_name, enabled=body.enabled)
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
    client_id: UUID, body: Annotated[ApplicationUpdate, Body(min_length=1)], service: ApplicationServiceDep
) -> ApplicationDetailResponse:
    application = await service.update_application(client_id, name=body.get("client_name"), enabled=body.get("enabled"))
    return ApplicationDetailResponse.model_validate(application)


@router.post("/{client_id}/rotate-secret", dependencies=[write_permission])
async def rotate_application_secret(
    client_id: UUID, request: Request, response: Response, service: ApplicationServiceDep
) -> ApplicationSecretRotatedResponse:
    if await request.body():
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Request body must be empty")

    client_secret, updated_at = await service.rotate_secret(client_id)
    response.headers["Cache-Control"] = "no-store"
    return ApplicationSecretRotatedResponse(client_id=client_id, client_secret=client_secret, updated_at=updated_at)
