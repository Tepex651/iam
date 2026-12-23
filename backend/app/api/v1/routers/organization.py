from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.dependencies.auth import get_current_user
from app.api.dependencies.service import get_organization_service
from app.api.v1.schemas.requests.organization import CreateOrganizationRequest
from app.api.v1.schemas.responses.organization import OrganizationListResponse, OrganizationResponse
from app.db.models.user import User
from app.service.organization_service import OrganizationService

router = APIRouter(prefix="/v1/organizations", tags=["organization"])
CurrentUserDep = Annotated[User, Depends(get_current_user)]
OrganizationServiceDep = Annotated[OrganizationService, Depends(get_organization_service)]


@router.get("")
async def list_organizations(user: CurrentUserDep, service: OrganizationServiceDep) -> OrganizationListResponse:
    organizations = await service.list_organizations(user_id=user.id)
    return OrganizationListResponse(
        data=[OrganizationResponse.model_validate(organization) for organization in organizations],
        count=len(organizations),
    )


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_organization(
    body: CreateOrganizationRequest, user: CurrentUserDep, service: OrganizationServiceDep
) -> OrganizationResponse:
    organization = await service.create_organization(user_id=user.id, name=body.name)
    return OrganizationResponse.model_validate(organization)
