from typing import Literal

from pydantic import Field

from app.api.v1.schemas.base import BaseQuerySchema


class PermissionListQuery(BaseQuerySchema):
    limit: int = Field(100, ge=1, le=1000)
    offset: int = Field(0, ge=0)
    sort_by: Literal["resource", "action"] = "resource"
    search: str | None = Field(None, max_length=255)
    resource: str | None = Field(None, max_length=50)
    action: str | None = Field(None, max_length=50)
