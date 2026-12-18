from typing import Annotated, TypedDict

from pydantic import ConfigDict, StrictBool, StringConstraints, with_config

from app.api.v1.schemas.base import BaseRequestSchema

type ApplicationName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class CreateApplicationRequest(BaseRequestSchema):
    model_config = ConfigDict(extra="forbid")

    client_name: ApplicationName
    enabled: StrictBool = False


@with_config(ConfigDict(extra="forbid"))
class ApplicationUpdate(TypedDict, total=False):
    client_name: ApplicationName
    enabled: StrictBool
