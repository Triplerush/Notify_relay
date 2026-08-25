import httpx
import pytest

from notify_relay.api.schemas import DeliveredResponse
from notify_relay.domain.exceptions import (
    MessageTooLongError,
    ProviderRateLimitedError,
    ProviderRejectedError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from tests.fakes import FakeNotificationSender


async def test_service_discovery_and_health_are_public(client: httpx.AsyncClient) -> None:
    assert (await client.get("/")).json()["docs"] == "/docs"
    assert (await client.get("/health/live")).json() == {"status": "ok"}
    assert (await client.get("/health/ready")).json() == {"status": "ok"}
    assert (await client.get("/docs")).status_code == 200


async def test_notification_is_delivered_synchronously(
    client: httpx.AsyncClient,
    fake_sender: FakeNotificationSender,
    auth_headers: dict[str, str],
    valid_payload: dict[str, str],
) -> None:
    response = await client.post(
        "/v1/notifications",
        headers={**auth_headers, "X-Request-ID": "agent-run-42"},
        json=valid_payload,
    )

    assert response.status_code == 200
    delivered = DeliveredResponse.model_validate(response.json())
    assert delivered.status == "delivered"
    assert delivered.request_id == "agent-run-42"
    assert delivered.provider_message_id == "42"
    assert response.headers["X-Request-ID"] == "agent-run-42"
    assert response.headers["X-RateLimit-Limit"] == "3"
    assert response.headers["X-RateLimit-Remaining"] == "2"
    assert fake_sender.calls[0].link == "https://example.com/runs/42"


@pytest.mark.parametrize("headers", [{}, {"X-API-Key": "wrong-key"}])
async def test_missing_or_invalid_api_key_is_rejected(
    client: httpx.AsyncClient,
    fake_sender: FakeNotificationSender,
    valid_payload: dict[str, str],
    headers: dict[str, str],
) -> None:
    response = await client.post("/v1/notifications", headers=headers, json=valid_payload)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"
    assert response.headers["WWW-Authenticate"] == "ApiKey"
    assert fake_sender.calls == []


@pytest.mark.parametrize(
    "payload",
    [
        {"body": "Missing title"},
        {"title": "Missing body"},
        {"title": "Title", "body": "Body", "unknown": "field"},
        {"title": "Invalid\nTitle", "body": "Body"},
        {"title": "Title", "body": "Body", "link": "not-a-url"},
    ],
)
async def test_invalid_payload_is_rejected_without_echoing_input(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
    payload: dict[str, str],
) -> None:
    response = await client.post("/v1/notifications", headers=auth_headers, json=payload)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"
    assert "Invalid\\nTitle" not in response.text


async def test_local_rate_limit_returns_retry_headers(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
    valid_payload: dict[str, str],
) -> None:
    responses = [
        await client.post("/v1/notifications", headers=auth_headers, json=valid_payload)
        for _ in range(4)
    ]

    assert [response.status_code for response in responses] == [200, 200, 200, 429]
    denied = responses[-1]
    assert denied.json()["error"]["code"] == "rate_limit_exceeded"
    assert int(denied.headers["Retry-After"]) >= 1
    assert denied.headers["X-RateLimit-Remaining"] == "0"


@pytest.mark.parametrize(
    ("error", "status_code", "code", "retry_after"),
    [
        (MessageTooLongError(actual=5000, maximum=4096), 422, "message_too_long", None),
        (ProviderRejectedError("400"), 502, "provider_rejected", None),
        (ProviderRateLimitedError(9), 503, "provider_rate_limited", "9"),
        (ProviderUnavailableError(), 503, "provider_unavailable", None),
        (ProviderTimeoutError(), 504, "provider_timeout", None),
    ],
)
async def test_delivery_errors_have_stable_public_contract(
    client: httpx.AsyncClient,
    fake_sender: FakeNotificationSender,
    auth_headers: dict[str, str],
    valid_payload: dict[str, str],
    error: Exception,
    status_code: int,
    code: str,
    retry_after: str | None,
) -> None:
    fake_sender.error = error

    response = await client.post("/v1/notifications", headers=auth_headers, json=valid_payload)

    assert response.status_code == status_code
    assert response.json()["error"]["code"] == code
    if retry_after is not None:
        assert response.headers["Retry-After"] == retry_after


async def test_request_id_is_generated_when_incoming_value_is_invalid(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
    valid_payload: dict[str, str],
) -> None:
    response = await client.post(
        "/v1/notifications",
        headers={**auth_headers, "X-Request-ID": "invalid request id"},
        json=valid_payload,
    )

    assert response.status_code == 200
    generated = response.headers["X-Request-ID"]
    assert generated != "invalid request id"
    assert response.json()["request_id"] == generated


async def test_openapi_documents_api_key_and_notification_contract(
    client: httpx.AsyncClient,
) -> None:
    schema = (await client.get("/openapi.json")).json()

    operation = schema["paths"]["/v1/notifications"]["post"]
    assert operation["security"] == [{"ApiKeyAuth": []}]
    security_scheme = schema["components"]["securitySchemes"]["ApiKeyAuth"]
    assert security_scheme["in"] == "header"
    assert security_scheme["name"] == "X-API-Key"
    assert set(schema["components"]["schemas"]["NotificationRequest"]["required"]) == {
        "title",
        "body",
    }


async def test_framework_http_errors_use_the_common_envelope(
    client: httpx.AsyncClient,
) -> None:
    not_found = await client.get("/does-not-exist")
    not_allowed = await client.get("/v1/notifications")

    assert not_found.status_code == 404
    assert not_found.json()["error"]["code"] == "not_found"
    assert not_allowed.status_code == 405
    assert not_allowed.json()["error"]["code"] == "method_not_allowed"


async def test_unexpected_error_is_sanitized(
    client: httpx.AsyncClient,
    fake_sender: FakeNotificationSender,
    auth_headers: dict[str, str],
    valid_payload: dict[str, str],
) -> None:
    fake_sender.error = RuntimeError("sensitive internal detail")

    response = await client.post("/v1/notifications", headers=auth_headers, json=valid_payload)

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "sensitive internal detail" not in response.text
