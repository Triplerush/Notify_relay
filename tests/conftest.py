from collections.abc import AsyncIterator

import httpx
import pytest
from pydantic import SecretStr

from notify_relay.bootstrap import create_app
from notify_relay.config.settings import (
    AppSettings,
    RateLimitSettings,
    SecuritySettings,
    Settings,
    TelegramSettings,
)
from tests.fakes import FakeNotificationSender

TEST_API_KEY = "test-api-key-0123456789-abcdefghijklmnopqrstuvwxyz"
TEST_BOT_TOKEN = "123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZ_abcdef12345"


@pytest.fixture
def settings() -> Settings:
    return Settings(
        app=AppSettings(environment="test", log_level="CRITICAL"),
        security=SecuritySettings(api_key=SecretStr(TEST_API_KEY)),
        telegram=TelegramSettings(
            bot_token=SecretStr(TEST_BOT_TOKEN),
            chat_id="1234567890",
        ),
        rate_limit=RateLimitSettings(
            capacity=3,
            refill_per_minute=30,
            max_buckets=20,
            stale_after_seconds=60,
        ),
    )


@pytest.fixture
def fake_sender() -> FakeNotificationSender:
    return FakeNotificationSender()


@pytest.fixture
async def client(
    settings: Settings,
    fake_sender: FakeNotificationSender,
) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(settings=settings, sender=fake_sender)
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as test_client,
    ):
        yield test_client


@pytest.fixture
def auth_headers() -> dict[str, str]:
    return {"X-API-Key": TEST_API_KEY}


@pytest.fixture
def valid_payload() -> dict[str, str]:
    return {
        "title": "Pruebas terminadas",
        "body": "La suite local pasó correctamente.",
        "source": "pytest",
        "severity": "success",
        "link": "https://example.com/runs/42",
    }
