from app.exceptions.base import DomainException


class ProjectNotFound(DomainException):
    error_type = "project_not_found"
    http_status = 404


class ProjectInactive(ProjectNotFound):
    """Internal lookup result. The API uses the same response as for a missing project."""


class ProjectCatalogueUnavailable(DomainException):
    error_type = "project_catalogue_unavailable"
    http_status = 503
