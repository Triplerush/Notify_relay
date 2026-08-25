import json
from collections.abc import Callable

import httpx
import pytest
from pydantic import SecretStr

from notify_relay.config.settings import NotificationSettings, TelegramSettings
from notify_relay.domain.exceptions import (
    ProviderRateLimitedError,
    ProviderRejectedError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from notify_relay.domain.models import Notification
from notify_relay.infrastructure.telegram.renderer import TelegramMessageRenderer
from notify_relay.infrastructure.telegram.sender import TelegramNotificationSender

TOKEN = "123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZ_abcdef12345"


def _settings() -> TelegramSettings:
    return TelegramSettings(bot_token=SecretStr(TOKEN), chat_id="1234567890")


def _sender(
    client: httpx.AsyncClient,
    *,
    disable_preview: bool = True,
) -> TelegramNotificationSender:
    notification_settings = NotificationSettings(disable_web_page_preview=disable_preview)
    return TelegramNotificationSender(
        settings=_settings(),
        notification_settings=notification_settings,
        renderer=TelegramMessageRenderer(4096),
        client=client,
    )


@pytest.mark.asyncio
async def test_sender_posts_expected_payload_and_returns_receipt() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == f"/bot{TOKEN}/sendMessage"
        payload = json.loads(request.content)
        assert payload["chat_id"] == "1234567890"
        assert payload["parse_mode"] == "HTML"
        assert payload["disable_web_page_preview"] is True
        assert "&lt;b&gt;" in payload["text"]
        return httpx.Response(200, json={"ok": True, "result": {"message_id": 99}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        receipt = await _sender(client).send(Notification(title="<b>", body="Body"))

    assert receipt.provider == "telegram"
    assert receipt.message_id == "99"


@pytest.mark.asyncio
async def test_sender_translates_provider_rate_limit() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            429,
            json={"ok": False, "error_code": 429, "parameters": {"retry_after": 7}},
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(ProviderRateLimitedError) as raised:
            await _sender(client).send(Notification(title="Title", body="Body"))

    assert raised.value.retry_after_seconds == 7


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status_code", "payload", "expected_error"),
    [
        (400, {"ok": False, "error_code": 400}, ProviderRejectedError),
        (500, {"ok": False}, ProviderUnavailableError),
        (200, {"ok": True, "result": {}}, ProviderUnavailableError),
        (200, {"ok": True, "result": {"message_id": False}}, ProviderUnavailableError),
    ],
)
async def test_sender_translates_provider_failures(
    status_code: int,
    payload: dict[str, object],
    expected_error: type[Exception],
) -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json=payload)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(expected_error):
            await _sender(client).send(Notification(title="Title", body="Body"))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("handler", "expected_error"),
    [
        (
            lambda request: (_ for _ in ()).throw(httpx.ReadTimeout("timeout", request=request)),
            ProviderTimeoutError,
        ),
        (
            lambda request: (_ for _ in ()).throw(
                httpx.ConnectError("unavailable", request=request)
            ),
            ProviderUnavailableError,
        ),
    ],
)
async def test_sender_translates_transport_failures(
    handler: Callable[[httpx.Request], httpx.Response],
    expected_error: type[Exception],
) -> None:
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(expected_error):
            await _sender(client).send(Notification(title="Title", body="Body"))


@pytest.mark.asyncio
async def test_sender_rejects_non_json_provider_response() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"not-json")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(ProviderUnavailableError):
            await _sender(client).send(Notification(title="Title", body="Body"))
