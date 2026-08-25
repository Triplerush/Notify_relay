from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI

from notify_relay import __version__
from notify_relay.api.errors import register_exception_handlers
from notify_relay.api.middleware import request_context_middleware
from notify_relay.api.routes import health, notifications
from notify_relay.application.send_notification import SendNotification
from notify_relay.config.settings import Settings, load_settings
from notify_relay.container import CloseCallback, Container
from notify_relay.domain.ports import NotificationSender
from notify_relay.infrastructure.observability.logging import configure_logging
from notify_relay.infrastructure.rate_limit.token_bucket import TokenBucketRateLimiter
from notify_relay.infrastructure.security.api_key import ApiKeyAuthenticator
from notify_relay.infrastructure.telegram.renderer import TelegramMessageRenderer
from notify_relay.infrastructure.telegram.sender import TelegramNotificationSender


def _build_container(
    settings: Settings,
    sender: NotificationSender | None,
) -> Container:
    close_callbacks: tuple[CloseCallback, ...] = ()
    if sender is None:
        http_client = httpx.AsyncClient(timeout=httpx.Timeout(settings.telegram.timeout_seconds))
        renderer = TelegramMessageRenderer(settings.notifications.max_visible_characters)
        sender = TelegramNotificationSender(
            settings=settings.telegram,
            notification_settings=settings.notifications,
            renderer=renderer,
            client=http_client,
        )
        close_callbacks = (http_client.aclose,)

    return Container(
        settings=settings,
        send_notification=SendNotification(sender),
        authenticator=ApiKeyAuthenticator(settings.security.api_key),
        rate_limiter=TokenBucketRateLimiter(
            capacity=settings.rate_limit.capacity,
            refill_per_second=settings.rate_limit.refill_per_second(),
            max_buckets=settings.rate_limit.max_buckets,
            stale_after_seconds=settings.rate_limit.stale_after_seconds,
        ),
        close_callbacks=close_callbacks,
    )


def create_app(
    settings: Settings | None = None,
    sender: NotificationSender | None = None,
) -> FastAPI:
    resolved_settings = settings or load_settings()
    configure_logging(resolved_settings.app.log_level)
    container = _build_container(resolved_settings, sender)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        yield
        await container.close()

    app = FastAPI(
        title="Notify Relay API",
        summary="Authenticated relay for synchronous Telegram notifications.",
        description=(
            "Notify Relay accepts a small provider-neutral envelope and delivers it to "
            "Telegram. Authenticate notification requests with `X-API-Key`."
        ),
        version=__version__,
        lifespan=lifespan,
        contact={"name": "Triplerush"},
        license_info={"name": "MIT"},
        openapi_tags=[
            {"name": "Notifications", "description": "Authenticated delivery operations."},
            {"name": "Service", "description": "Unauthenticated operational probes."},
        ],
    )
    app.state.container = container
    app.middleware("http")(request_context_middleware)
    register_exception_handlers(app)
    app.include_router(health.router)
    app.include_router(notifications.router)
    return app
