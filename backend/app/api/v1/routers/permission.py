from typing import Annotated

from fastapi import APIRouter, Depends, Security, status

from app.api.dependencies.auth import require_permission
from app.api.dependencies.service import get_permission_service
from app.api.v1.schemas.queries.permission import PermissionListQuery
from app.api.v1.schemas.requests.permission import CreatePermissionRequest
from app.api.v1.schemas.responses.permission import PermissionListResponse, PermissionResponse
from app.constants import ACCESS_MANAGE
from app.service.permission_service import PermissionService

router = APIRouter(prefix="/v1/permissions", tags=["permission"])
read_permission = Security(require_permission("permission:read"))
write_permission = Security(require_permission(ACCESS_MANAGE))
PermissionServiceDep = Annotated[PermissionService, Depends(get_permission_service)]


@router.get("", dependencies=[read_permission])
async def get_permissions(
    query: Annotated[PermissionListQuery, Depends()],
    service: PermissionServiceDep,
) -> PermissionListResponse:
    permissions, count = await service.list(
        limit=query.limit,
        offset=query.offset,
        sort_by=query.sort_by,
        sort_order=query.sort_order,
        search=query.search,
        resource=query.resource,
        action=query.action,
    )

    return PermissionListResponse(
        data=[PermissionResponse.model_validate(item) for item in permissions],
        count=count,
    )


@router.post("", status_code=status.HTTP_201_CREATED, dependencies=[write_permission])
async def create_permission(body: CreatePermissionRequest, service: PermissionServiceDep) -> PermissionResponse:
    permission = await service.create(body.resource, body.action, body.description)
    return PermissionResponse.model_validate(permission)


@router.get("/resources", dependencies=[read_permission])
async def list_resources(service: PermissionServiceDep) -> list[str]:
    return list(await service.list_resources())
