from datetime import datetime
from uuid import UUID

from pydantic import ConfigDict, Field

from app.api.v1.schemas.base import BaseResponseSchema, ListResponse


class ApplicationResponse(BaseResponseSchema):
    client_id: UUID = Field(validation_alias="id")
    client_name: str = Field(validation_alias="name")
    enabled: bool
    created_at: datetime


class ApplicationDetailResponse(ApplicationResponse):
    updated_at: datetime


class ApplicationCreatedResponse(ApplicationResponse):
    model_config = ConfigDict(validate_by_name=True)

    client_secret: str
    client_secret_expires_at: int = 0


class ApplicationSecretRotatedResponse(BaseResponseSchema):
    client_id: UUID
    client_secret: str
    client_secret_expires_at: int = 0
    updated_at: datetime


class ApplicationListResponse(ListResponse[ApplicationResponse]):
    pass
