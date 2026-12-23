from uuid import UUID

from pydantic import BaseModel, Field


class ProjectListQuery(BaseModel):
    organization_id: UUID
    limit: int = Field(100, ge=1, le=1000)
    offset: int = Field(0, ge=0)
