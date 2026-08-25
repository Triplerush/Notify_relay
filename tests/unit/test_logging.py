import json
import logging

from notify_relay.infrastructure.observability.logging import (
    JsonFormatter,
    bind_request_id,
    current_request_id,
    reset_request_id,
)


def test_json_formatter_serializes_only_safe_extra_fields() -> None:
    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="safe_event",
        args=(),
        exc_info=None,
    )
    record.request_id = "request-1"
    record.status_code = 200
    record.body = "never-log-this"
    record.api_key = "also-secret"

    payload = json.loads(JsonFormatter().format(record))

    assert payload["event"] == "safe_event"
    assert payload["request_id"] == "request-1"
    assert payload["status_code"] == 200
    assert "body" not in payload
    assert "api_key" not in payload


def test_request_id_context_can_be_bound_and_reset() -> None:
    token = bind_request_id("context-request")
    try:
        assert current_request_id() == "context-request"
        record = logging.LogRecord("test", logging.INFO, __file__, 1, "event", (), None)
        assert json.loads(JsonFormatter().format(record))["request_id"] == "context-request"
    finally:
        reset_request_id(token)

    assert current_request_id() is None
