from uuid import UUID

from app.api.v1.schemas.base import BaseResponseSchema, ListResponse


class OrganizationResponse(BaseResponseSchema):
    id: UUID
    name: str


class OrganizationListResponse(ListResponse[OrganizationResponse]):
    pass
