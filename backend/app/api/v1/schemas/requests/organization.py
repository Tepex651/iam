from typing import Annotated

from pydantic import ConfigDict, StringConstraints

from app.api.v1.schemas.base import BaseRequestSchema


class CreateOrganizationRequest(BaseRequestSchema):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
