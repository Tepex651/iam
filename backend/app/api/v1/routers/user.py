from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Security

from app.api.dependencies.auth import require_permission
from app.api.dependencies.service import get_user_service
from app.api.v1.schemas.requests.user import ActivateUserRequest, UpdateUserRoleRequest, UserListQuery
from app.api.v1.schemas.responses.user import AdminUserResponse, UserListResponse, UserResponse
from app.constants import ACCESS_MANAGE
from app.service.user_service import UserService

router = APIRouter(prefix="/v1/users", tags=["user"])
read_permission = Security(require_permission("user:read"))
assign_role_permission = Security(require_permission(ACCESS_MANAGE))


@router.get("", dependencies=[read_permission])
async def get_users(
    query: Annotated[UserListQuery, Depends()],
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> UserListResponse:
    users, count = await user_service.get_users(
        limit=query.limit,
        offset=query.offset,
        sort_by=query.sort_by,
        sort_order=query.sort_order,
    )
    return UserListResponse(data=[AdminUserResponse.model_validate(user) for user in users], count=count)


@router.get("/assignable-roles", dependencies=[assign_role_permission])
async def list_assignable_roles(
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> list[str]:
    return list(await user_service.list_assignable_roles())


@router.get("/{user_id}", dependencies=[read_permission])
async def get_user(
    user_id: UUID,
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> AdminUserResponse:
    user = await user_service.get_user(user_id=user_id)
    return AdminUserResponse.model_validate(user)


@router.patch("/{user_id}/role", dependencies=[assign_role_permission])
async def patch_user_role(
    user_id: UUID,
    body: UpdateUserRoleRequest,
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> UserResponse:
    await user_service.assign_role(user_id=user_id, role_name=body.role)
    user = await user_service.get_user(user_id=user_id)
    return UserResponse.model_validate(user)


@router.patch("/{user_id}/active", dependencies=[Security(require_permission("user:set_active"))])
async def patch_user_active(
    user_id: UUID, body: ActivateUserRequest, user_service: Annotated[UserService, Depends(get_user_service)]
) -> UserResponse:
    await user_service.set_active(user_id=user_id, active=body.active)
    user = await user_service.get_user(user_id=user_id)
    return UserResponse.model_validate(user)
