from typing import Annotated, cast

from fastapi import Depends, Request, Response, Security
from fastapi.security import APIKeyHeader

from notify_relay.api.errors import ApiError
from notify_relay.application.send_notification import SendNotification
from notify_relay.container import Container
from notify_relay.infrastructure.security.api_key import AuthenticatedClient

api_key_scheme = APIKeyHeader(
    name="X-API-Key",
    scheme_name="ApiKeyAuth",
    description="API key configured by the Notify Relay owner.",
    auto_error=False,
)


def get_container(request: Request) -> Container:
    return cast(Container, request.app.state.container)


def get_send_notification(
    container: Annotated[Container, Depends(get_container)],
) -> SendNotification:
    return container.send_notification


def require_authenticated_client(
    provided_api_key: Annotated[str | None, Security(api_key_scheme)],
    container: Annotated[Container, Depends(get_container)],
) -> AuthenticatedClient:
    authenticated_client = container.authenticator.authenticate(provided_api_key)
    if authenticated_client is None:
        raise ApiError(
            status_code=401,
            code="unauthorized",
            message="A valid API key is required.",
            headers={"WWW-Authenticate": "ApiKey"},
        )
    return authenticated_client


async def enforce_rate_limit(
    response: Response,
    client: Annotated[AuthenticatedClient, Depends(require_authenticated_client)],
    container: Annotated[Container, Depends(get_container)],
) -> AuthenticatedClient:
    decision = await container.rate_limiter.consume(client.key_id)
    headers = {
        "X-RateLimit-Limit": str(decision.limit),
        "X-RateLimit-Remaining": str(decision.remaining),
    }
    for name, value in headers.items():
        response.headers[name] = value
    if not decision.allowed:
        retry_after = decision.retry_after_seconds or 1
        raise ApiError(
            status_code=429,
            code="rate_limit_exceeded",
            message="The local notification rate limit was exceeded.",
            headers={**headers, "Retry-After": str(retry_after)},
        )
    return client
