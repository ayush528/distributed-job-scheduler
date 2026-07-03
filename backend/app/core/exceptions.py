"""
Application exception hierarchy.

All custom exceptions inherit from AppError, which carries an HTTP status code
and a machine-readable error code. FastAPI exception handlers translate these
into consistent JSON responses.
"""
from typing import Any


class AppError(Exception):
    """Base class for all application-specific errors."""

    status_code: int = 500
    error_code: str = "INTERNAL_ERROR"
    message: str = "An unexpected error occurred."

    def __init__(
        self,
        message: str | None = None,
        *,
        detail: Any = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.message = message or self.__class__.message
        self.detail = detail
        self.headers = headers
        super().__init__(self.message)


# ── 400 Bad Request ──────────────────────────────────────────────────────────

class ValidationError(AppError):
    status_code = 400
    error_code = "VALIDATION_ERROR"
    message = "Request validation failed."


class InvalidStateTransition(AppError):
    status_code = 400
    error_code = "INVALID_STATE_TRANSITION"
    message = "The requested state transition is not allowed."


class InvalidCronExpression(AppError):
    status_code = 400
    error_code = "INVALID_CRON_EXPRESSION"
    message = "The cron expression is invalid."


# ── 401 Unauthorized ─────────────────────────────────────────────────────────

class AuthenticationError(AppError):
    status_code = 401
    error_code = "AUTHENTICATION_ERROR"
    message = "Authentication required."


class InvalidCredentials(AuthenticationError):
    error_code = "INVALID_CREDENTIALS"
    message = "Invalid email or password."


class TokenExpired(AuthenticationError):
    error_code = "TOKEN_EXPIRED"
    message = "Access token has expired."


class TokenInvalid(AuthenticationError):
    error_code = "TOKEN_INVALID"
    message = "Access token is invalid."


# ── 403 Forbidden ─────────────────────────────────────────────────────────────

class PermissionDenied(AppError):
    status_code = 403
    error_code = "PERMISSION_DENIED"
    message = "You do not have permission to perform this action."


# ── 404 Not Found ─────────────────────────────────────────────────────────────

class NotFound(AppError):
    status_code = 404
    error_code = "NOT_FOUND"
    message = "The requested resource was not found."


class OrganizationNotFound(NotFound):
    error_code = "ORGANIZATION_NOT_FOUND"
    message = "Organization not found."


class ProjectNotFound(NotFound):
    error_code = "PROJECT_NOT_FOUND"
    message = "Project not found."


class QueueNotFound(NotFound):
    error_code = "QUEUE_NOT_FOUND"
    message = "Queue not found."


class JobNotFound(NotFound):
    error_code = "JOB_NOT_FOUND"
    message = "Job not found."


class ExecutionNotFound(NotFound):
    error_code = "EXECUTION_NOT_FOUND"
    message = "Job execution not found."


class WorkerNotFound(NotFound):
    error_code = "WORKER_NOT_FOUND"
    message = "Worker not found."


class DLQEntryNotFound(NotFound):
    error_code = "DLQ_ENTRY_NOT_FOUND"
    message = "Dead letter queue entry not found."


class RetryPolicyNotFound(NotFound):
    error_code = "RETRY_POLICY_NOT_FOUND"
    message = "Retry policy not found."


# ── 409 Conflict ──────────────────────────────────────────────────────────────

class Conflict(AppError):
    status_code = 409
    error_code = "CONFLICT"
    message = "Resource already exists."


class DuplicateEmail(Conflict):
    error_code = "DUPLICATE_EMAIL"
    message = "A user with this email already exists."


class DuplicateSlug(Conflict):
    error_code = "DUPLICATE_SLUG"
    message = "A resource with this slug already exists."


# ── 422 Unprocessable ─────────────────────────────────────────────────────────

class UnprocessableEntity(AppError):
    status_code = 422
    error_code = "UNPROCESSABLE_ENTITY"
    message = "Unable to process the request."


# ── 429 Rate Limit ────────────────────────────────────────────────────────────

class RateLimitExceeded(AppError):
    status_code = 429
    error_code = "RATE_LIMIT_EXCEEDED"
    message = "Rate limit exceeded. Please slow down."


# ── 503 Service Unavailable ───────────────────────────────────────────────────

class ServiceUnavailable(AppError):
    status_code = 503
    error_code = "SERVICE_UNAVAILABLE"
    message = "Service temporarily unavailable."
