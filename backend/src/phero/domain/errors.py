"""Domain exception hierarchy mapped to RFC 9457 problem+json at the API edge."""

from __future__ import annotations


class DomainError(Exception):
    """Base error for domain and business-rule failures."""

    default_status_code: int = 400
    default_code: str = "DOMAIN_ERROR"
    default_title: str = "Domain error"

    def __init__(
        self,
        detail: str,
        *,
        code: str | None = None,
        title: str | None = None,
        status_code: int | None = None,
    ) -> None:
        super().__init__(detail)
        self.detail = detail
        self.code = code or self.default_code
        self.title = title or self.default_title
        self.status_code = status_code if status_code is not None else self.default_status_code

    @property
    def problem_type(self) -> str:
        slug = self.code.lower().replace("_", "-")
        return f"/problems/{slug}"


class ValidationError(DomainError):
    """Raised when a domain invariant or input rule is violated."""

    default_status_code = 422
    default_code = "VALIDATION_ERROR"
    default_title = "Validation error"


class UnauthorizedError(DomainError):
    """Raised when authentication is missing or invalid."""

    default_status_code = 401
    default_code = "UNAUTHORIZED"
    default_title = "Authentication required"


class ForbiddenError(DomainError):
    """Raised when the caller lacks permission for an action."""

    default_status_code = 403
    default_code = "FORBIDDEN"
    default_title = "Forbidden"


class NotFoundError(DomainError):
    """Raised when a resource does not exist or belongs to another tenant."""

    default_status_code = 404
    default_code = "NOT_FOUND"
    default_title = "Resource not found"


class ConflictError(DomainError):
    """Raised when an operation conflicts with the current resource state."""

    default_status_code = 409
    default_code = "CONFLICT"
    default_title = "State conflict"


class PayloadTooLargeError(DomainError):
    """Raised when an uploaded file exceeds the configured maximum size."""

    default_status_code = 413
    default_code = "PAYLOAD_TOO_LARGE"
    default_title = "Payload too large"


class RateLimitedError(DomainError):
    """Raised when a user asks for something too often."""

    default_status_code = 429
    default_code = "RATE_LIMITED"
    default_title = "Too many requests"


class ServiceUnavailableError(DomainError):
    """Raised when a required service or dependency is not ready."""

    default_status_code = 503
    default_code = "SERVICE_NOT_READY"
    default_title = "Service not ready"
