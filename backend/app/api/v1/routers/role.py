from typing import Annotated

from fastapi import APIRouter, Depends, Path, Security, status

from app.api.dependencies.auth import admin_only
from app.api.dependencies.service import get_role_service
from app.api.v1.schemas.queries.role import RoleListQuery
from app.api.v1.schemas.requests.role import CreateRoleRequest, SaveRoleRequest
from app.api.v1.schemas.responses.role import RoleListResponse, RoleResponse
from app.service.role_service import RoleService

router = APIRouter(prefix="/v1/roles", tags=["role"], dependencies=[Security(admin_only)])
RoleServiceDep = Annotated[RoleService, Depends(get_role_service)]
RoleID = Annotated[int, Path(ge=1, le=2_147_483_647)]


@router.get("")
async def list_roles(query: Annotated[RoleListQuery, Depends()], service: RoleServiceDep) -> RoleListResponse:
    roles, count = await service.get_roles(
        limit=query.limit, offset=query.offset, sort_by=query.sort_by, sort_order=query.sort_order, search=query.search
    )
    return RoleListResponse(data=[RoleResponse.from_role(role) for role in roles], count=count)


@router.get("/{role_id}")
async def get_role(role_id: RoleID, service: RoleServiceDep) -> RoleResponse:
    return RoleResponse.from_role(await service.get(role_id))


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_role(body: CreateRoleRequest, service: RoleServiceDep) -> RoleResponse:
    return RoleResponse.from_role(await service.create(body.name, body.description, body.permissions))


@router.put("/{role_id}")
async def update_role(role_id: RoleID, body: SaveRoleRequest, service: RoleServiceDep) -> RoleResponse:
    return RoleResponse.from_role(await service.update(role_id, body.name, body.description, body.permissions))
