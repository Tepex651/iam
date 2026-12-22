from app.api.v1.schemas.base import BaseResponseSchema
from app.db.models.role import Role


class RoleResponse(BaseResponseSchema):
    id: int
    name: str
    description: str | None
    permissions: list[str]

    @classmethod
    def from_role(cls, role: Role) -> "RoleResponse":
        return cls(
            id=role.id,
            name=role.name,
            description=role.description,
            permissions=sorted(permission.code for permission in role.permissions),
        )


class RoleListResponse(BaseResponseSchema):
    data: list[RoleResponse]
    count: int
