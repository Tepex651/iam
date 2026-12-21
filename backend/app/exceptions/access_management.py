from app.exceptions.base import DomainException


class PermissionAlreadyExists(DomainException):
    error_type = "permission_already_exists"
    http_status = 409


class RoleAlreadyExists(DomainException):
    error_type = "role_already_exists"
    http_status = 409


class ManagedRoleNotFound(DomainException):
    error_type = "role_not_found"
    http_status = 404


class SystemRoleReadOnly(DomainException):
    error_type = "system_role_read_only"
    http_status = 403


class UnknownRolePermissions(DomainException):
    error_type = "unknown_role_permissions"
    http_status = 422
