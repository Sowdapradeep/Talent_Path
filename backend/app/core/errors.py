"""Typed domain errors, mapped to HTTP codes by the API layer (Section 5.4)."""


class DomainError(Exception):
    """Base of the business-rule errors; each has an HTTP status and a short code the API returns."""
    status = 400
    code = "domain_error"

    def __init__(self, message: str, code: str | None = None):
        super().__init__(message)
        self.message = message
        if code:
            self.code = code


class NotFound(DomainError):
    """The thing asked for does not exist or is not visible to this user (HTTP 404)."""
    status = 404
    code = "not_found"


class Forbidden(DomainError):
    """The user's role or scope does not allow this (HTTP 403)."""
    status = 403
    code = "forbidden"


class Conflict(DomainError):
    """The request clashes with the current state, such as a duplicate or a stale edit (HTTP 409)."""
    status = 409
    code = "conflict"


class Invalid(DomainError):
    """The input breaks a rule (HTTP 422)."""
    status = 422
    code = "invalid"


class ExternalServiceError(DomainError):
    """An outside service needed for this (such as Exercism, Judge0 or email) is unavailable (HTTP 503)."""
    status = 503
    code = "external_service_unavailable"
