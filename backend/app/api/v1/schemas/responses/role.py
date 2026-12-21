from app.api.v1.schemas.base import BaseResponseSchema
from app.constants import Roles
from app.db.models.role import Role


class RoleResponse(BaseResponseSchema):
    id: int
    name: str
    description: str | None
    permissions: list[str]
    editable: bool

    @classmethod
    def from_role(cls, role: Role) -> "RoleResponse":
        return cls(
            id=role.id,
            name=role.name,
            description=role.description,
            permissions=sorted(permission.code for permission in role.permissions),
            editable=role.name not in Roles,
        )


class RoleListResponse(BaseResponseSchema):
    data: list[RoleResponse]
    count: int
