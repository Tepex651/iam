from collections.abc import Callable
from typing import Annotated
from uuid import UUID

from fastapi import Cookie, Depends, HTTPException, status

from app.api.dependencies.service import get_token_service, get_user_service
from app.db.models.user import User
from app.exceptions.auth import AccountDisabled, EmailNotVerified, InvalidSession
from app.exceptions.token import TokenExpired, TokenValidatorMismatch
from app.exceptions.user import UserNotFound
from app.service.token_service import TokenService
from app.service.user_service import UserService


def require_access_token(
    token_service: Annotated[TokenService, Depends(get_token_service)],
    token: str | None = Cookie(default=None, alias="access_token"),
) -> UUID:
    if not token:
        raise InvalidSession()

    try:
        decoded = token_service.verify_access_token(token=token)
        return UUID(decoded["sub"])

    except (TokenExpired, TokenValidatorMismatch, KeyError, TypeError, ValueError) as err:
        raise InvalidSession() from err


async def get_current_user(
    user_id: Annotated[UUID, Depends(require_access_token)],
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> User:
    try:
        user = await user_service.get_user(user_id)
    except UserNotFound as err:
        raise InvalidSession() from err

    if not user.active:
        raise AccountDisabled()

    if not user.email_confirmed:
        raise EmailNotVerified()

    return user


def require_permission(code: str) -> Callable[[User], User]:
    def check_permission(user: Annotated[User, Depends(get_current_user)]) -> User:
        if user.role is None or not any(permission.code == code for permission in user.role.permissions):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Permission denied",
            )

        return user

    return check_permission
