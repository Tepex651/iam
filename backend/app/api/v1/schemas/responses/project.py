from uuid import UUID

from app.api.v1.schemas.base import BaseResponseSchema, ListResponse


class ProjectResponse(BaseResponseSchema):
    id: UUID
    organization_id: UUID
    name: str


class ProjectListResponse(ListResponse[ProjectResponse]):
    pass
