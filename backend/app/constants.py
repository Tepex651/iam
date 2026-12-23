from enum import StrEnum

USERNAME_MAX_LENGTH = 50
USER_EMAIL_MAX_LENGTH = 50
ACCESS_MANAGE = "access:manage"


class Roles(StrEnum):
    ADMIN = "admin"
    ADMIN_VIEWER = "admin_viewer"
    USER = "user"


class RoleScope(StrEnum):
    PLATFORM = "platform"
    ORGANIZATION = "organization"
    PROJECT = "project"


PROJECT_VIEWER = "viewer"
PROJECT_READ = "project:read"


class Resources(StrEnum):
    USER = "user"
    ROLE = "role"
    PERMISSION = "permission"
    TOKEN = "token"  # noqa: S105


class Actions(StrEnum):
    MANAGE = "manage"
    READ = "read"
