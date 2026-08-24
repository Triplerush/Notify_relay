import re
from typing import Literal

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_TELEGRAM_TOKEN_PATTERN = re.compile(r"^[0-9]+:[A-Za-z0-9_-]{20,}$")
_CHAT_ID_PATTERN = re.compile(r"^-?[0-9]+$")


class AppSettings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    environment: Literal["local", "test", "staging", "production"] = "local"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)


class SecuritySettings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    api_key: SecretStr = Field(min_length=32)

    @field_validator("api_key")
    @classmethod
    def api_key_must_not_be_placeholder(cls, value: SecretStr) -> SecretStr:
        raw_value = value.get_secret_value()
        if raw_value.startswith("replace-with-"):
            raise ValueError("SECURITY__API_KEY must be replaced")
        return value


class TelegramSettings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    bot_token: SecretStr = Field(min_length=24)
    chat_id: str
    api_base_url: AnyHttpUrl = AnyHttpUrl("https://api.telegram.org")
    timeout_seconds: float = Field(default=10.0, ge=1.0, le=30.0)

    @field_validator("bot_token")
    @classmethod
    def validate_bot_token(cls, value: SecretStr) -> SecretStr:
        if not _TELEGRAM_TOKEN_PATTERN.fullmatch(value.get_secret_value()):
            raise ValueError("TELEGRAM__BOT_TOKEN has an invalid format")
        return value

    @field_validator("chat_id")
    @classmethod
    def validate_chat_id(cls, value: str) -> str:
        normalized = value.strip()
        if not _CHAT_ID_PATTERN.fullmatch(normalized):
            raise ValueError("TELEGRAM__CHAT_ID must be an integer identifier")
        return normalized


class NotificationSettings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    max_visible_characters: int = Field(default=4096, ge=256, le=4096)
    disable_web_page_preview: bool = True


class RateLimitSettings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    capacity: int = Field(default=3, ge=1, le=1000)
    refill_per_minute: float = Field(default=30.0, gt=0.0, le=10000.0)
    max_buckets: int = Field(default=1000, ge=1, le=100000)
    stale_after_seconds: float = Field(default=3600.0, ge=60.0, le=86400.0)

    def refill_per_second(self) -> float:
        return self.refill_per_minute / 60.0


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        env_ignore_empty=True,
        extra="ignore",
    )

    app: AppSettings = Field(default_factory=AppSettings)
    security: SecuritySettings
    telegram: TelegramSettings
    notifications: NotificationSettings = Field(default_factory=NotificationSettings)
    rate_limit: RateLimitSettings = Field(default_factory=RateLimitSettings)


def load_settings() -> Settings:
    return Settings()
