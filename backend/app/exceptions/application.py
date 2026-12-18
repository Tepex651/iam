from app.exceptions.base import DomainException


class ApplicationNotFound(DomainException):
    error_type = "application_not_found"
    http_status = 404
