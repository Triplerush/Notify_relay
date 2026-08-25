import logging
from collections.abc import Mapping
from typing import cast

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ExceptionHandler

from notify_relay.domain.exceptions import (
    MessageTooLongError,
    NotificationDeliveryError,
    ProviderRateLimitedError,
    ProviderRejectedError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from notify_relay.infrastructure.observability.logging import current_request_id

logger = logging.getLogger(__name__)


class ApiError(Exception):
    def __init__(
        self,
        *,
        status_code: int,
        code: str,
        message: str,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        self.headers = dict(headers or {})
        super().__init__(message)


def _request_id(request: Request) -> str:
    state_request_id = getattr(request.state, "request_id", None)
    if isinstance(state_request_id, str):
        return state_request_id
    return current_request_id() or "unavailable"


def _error_response(
    request: Request,
    *,
    status_code: int,
    code: str,
    message: str,
    headers: Mapping[str, str] | None = None,
    details: list[dict[str, str]] | None = None,
) -> JSONResponse:
    request_id = _request_id(request)
    response_headers = {"X-Request-ID": request_id, **dict(headers or {})}
    error: dict[str, object] = {
        "code": code,
        "message": message,
        "request_id": request_id,
    }
    if details:
        error["details"] = details
    return JSONResponse(
        status_code=status_code,
        content={"error": error},
        headers=response_headers,
    )


async def api_error_handler(request: Request, error: ApiError) -> JSONResponse:
    logger.warning("api_request_rejected", extra={"error_code": error.code})
    return _error_response(
        request,
        status_code=error.status_code,
        code=error.code,
        message=error.message,
        headers=error.headers,
    )


async def validation_error_handler(
    request: Request,
    error: RequestValidationError,
) -> JSONResponse:
    details = []
    for issue in error.errors():
        location = [str(part) for part in issue["loc"] if part not in {"body", "query"}]
        details.append(
            {
                "field": ".".join(location) or "request",
                "code": str(issue["type"]),
            }
        )
    logger.warning("api_validation_failed", extra={"error_code": "invalid_request"})
    return _error_response(
        request,
        status_code=422,
        code="invalid_request",
        message="The request payload is invalid.",
        details=details,
    )


async def delivery_error_handler(
    request: Request,
    error: NotificationDeliveryError,
) -> JSONResponse:
    headers: dict[str, str] = {}
    provider_code: str | None = None
    if isinstance(error, MessageTooLongError):
        status_code = 422
        code = "message_too_long"
        message = "The rendered notification exceeds the provider limit."
    elif isinstance(error, ProviderRateLimitedError):
        status_code = 503
        code = "provider_rate_limited"
        message = "The notification provider is rate limiting requests."
        headers["Retry-After"] = str(error.retry_after_seconds)
    elif isinstance(error, ProviderRejectedError):
        status_code = 502
        code = "provider_rejected"
        message = "The notification provider rejected the request."
        provider_code = error.provider_code
    elif isinstance(error, ProviderTimeoutError):
        status_code = 504
        code = "provider_timeout"
        message = "The notification provider did not answer in time."
    elif isinstance(error, ProviderUnavailableError):
        status_code = 503
        code = "provider_unavailable"
        message = "The notification provider is temporarily unavailable."
    else:
        status_code = 503
        code = "delivery_failed"
        message = "The notification could not be delivered."

    logger.warning(
        "notification_delivery_failed",
        extra={
            "error_code": code,
            "provider": "telegram",
            "provider_code": provider_code,
        },
    )
    return _error_response(
        request,
        status_code=status_code,
        code=code,
        message=message,
        headers=headers,
    )


async def http_error_handler(
    request: Request,
    error: StarletteHTTPException,
) -> JSONResponse:
    if error.status_code == 404:
        code = "not_found"
        message = "The requested resource does not exist."
    elif error.status_code == 405:
        code = "method_not_allowed"
        message = "The HTTP method is not allowed for this resource."
    else:
        code = "http_error"
        message = "The HTTP request could not be processed."
    return _error_response(
        request,
        status_code=error.status_code,
        code=code,
        message=message,
        headers=error.headers,
    )


async def unexpected_error_handler(request: Request, error: Exception) -> JSONResponse:
    logger.error(
        "unhandled_application_error",
        extra={"error_code": "internal_error", "exception_type": type(error).__name__},
    )
    return _error_response(
        request,
        status_code=500,
        code="internal_error",
        message="An unexpected internal error occurred.",
    )


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, cast(ExceptionHandler, api_error_handler))
    app.add_exception_handler(
        RequestValidationError,
        cast(ExceptionHandler, validation_error_handler),
    )
    app.add_exception_handler(
        NotificationDeliveryError,
        cast(ExceptionHandler, delivery_error_handler),
    )
    app.add_exception_handler(
        StarletteHTTPException,
        cast(ExceptionHandler, http_error_handler),
    )
    app.add_exception_handler(Exception, unexpected_error_handler)
