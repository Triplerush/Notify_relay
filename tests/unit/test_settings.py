import pytest
from pydantic import SecretStr, ValidationError

from notify_relay.config.settings import (
    RateLimitSettings,
    SecuritySettings,
    TelegramSettings,
)


def test_security_key_must_be_long_and_not_a_placeholder() -> None:
    with pytest.raises(ValidationError):
        SecuritySettings(api_key=SecretStr("short"))

    with pytest.raises(ValidationError):
        SecuritySettings(api_key=SecretStr("replace-with-a-value-that-is-definitely-long-enough"))


@pytest.mark.parametrize(
    ("token", "chat_id"),
    [
        ("not-a-token-but-it-is-long-enough", "123"),
        ("123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZ_abcdef12345", "not-an-id"),
    ],
)
def test_telegram_credentials_are_validated(token: str, chat_id: str) -> None:
    with pytest.raises(ValidationError):
        TelegramSettings(bot_token=SecretStr(token), chat_id=chat_id)


def test_rate_limit_exposes_refill_per_second() -> None:
    settings = RateLimitSettings(refill_per_minute=30)

    assert settings.refill_per_second() == 0.5
