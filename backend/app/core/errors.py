"""Typed domain errors, mapped to HTTP codes by the API layer (Section 5.4)."""


class DomainError(Exception):
    status = 400
    code = "domain_error"

    def __init__(self, message: str, code: str | None = None):
        super().__init__(message)
        self.message = message
        if code:
            self.code = code


class NotFound(DomainError):
    status = 404
    code = "not_found"


class Forbidden(DomainError):
    status = 403
    code = "forbidden"


class Conflict(DomainError):
    status = 409
    code = "conflict"


class Invalid(DomainError):
    status = 422
    code = "invalid"


class ExternalServiceError(DomainError):
    status = 503
    code = "external_service_unavailable"
