from typing import Annotated

from pydantic import StringConstraints

from app.api.v1.schemas.base import BaseRequestSchema

CodePart = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50, pattern=r"^[^:\s]+$")]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)]


class CreatePermissionRequest(BaseRequestSchema):
    resource: CodePart
    action: CodePart
    description: Description | None = None
