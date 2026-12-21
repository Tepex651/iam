from typing import Annotated

from pydantic import Field, StringConstraints

from app.api.v1.schemas.base import BaseRequestSchema
from app.api.v1.schemas.requests.permission import Description

PermissionCode = Annotated[str, StringConstraints(max_length=101, pattern=r"^[^:]+:[^:]+$")]


class SaveRoleRequest(BaseRequestSchema):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
    description: Description | None = None
    permissions: set[PermissionCode]


class CreateRoleRequest(SaveRoleRequest):
    permissions: set[PermissionCode] = Field(default_factory=set)
