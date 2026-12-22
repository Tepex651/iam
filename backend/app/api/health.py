from typing import Literal

from fastapi import APIRouter, Request, Response, status
from pydantic import BaseModel

router = APIRouter(prefix="/health", include_in_schema=False)


class HealthResponse(BaseModel):
    status: Literal["ok", "ready", "not_ready"]


@router.get("/live")
async def live() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get("/ready")
async def ready(request: Request, response: Response) -> HealthResponse:
    if request.app.state.ready:
        return HealthResponse(status="ready")

    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthResponse(status="not_ready")
