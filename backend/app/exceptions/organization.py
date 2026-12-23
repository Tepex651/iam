from app.exceptions.base import DomainException


class OrganizationCreationUnavailable(DomainException):
    error_type = "organization_creation_unavailable"
    http_status = 503
