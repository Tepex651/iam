from typing import Literal

from pydantic import Field

from app.api.v1.schemas.base import BaseQuerySchema


class RoleListQuery(BaseQuerySchema):
    limit: int = Field(100, ge=1, le=1000)
    offset: int = Field(0, ge=0)
    sort_by: Literal["name"] = "name"
    search: str | None = Field(None, max_length=255)
