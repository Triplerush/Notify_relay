from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from notify_relay.application.send_notification import SendNotification
from notify_relay.config.settings import Settings
from notify_relay.infrastructure.rate_limit.token_bucket import TokenBucketRateLimiter
from notify_relay.infrastructure.security.api_key import ApiKeyAuthenticator

CloseCallback = Callable[[], Awaitable[None]]


@dataclass(slots=True)
class Container:
    settings: Settings
    send_notification: SendNotification
    authenticator: ApiKeyAuthenticator
    rate_limiter: TokenBucketRateLimiter
    close_callbacks: tuple[CloseCallback, ...] = field(default_factory=tuple, repr=False)

    async def close(self) -> None:
        for callback in reversed(self.close_callbacks):
            await callback()
