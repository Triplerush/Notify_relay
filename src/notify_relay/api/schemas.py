from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator

Title = Annotated[str, Field(min_length=1, max_length=200)]
Body = Annotated[str, Field(min_length=1, max_length=3500)]
Source = Annotated[str, Field(min_length=1, max_length=100)]
Severity = Annotated[str, Field(min_length=1, max_length=32)]


def _contains_forbidden_control(value: str, *, allow_multiline: bool) -> bool:
    allowed = {"\n", "\r", "\t"} if allow_multiline else set()
    return any(
        (ord(character) < 32 and character not in allowed) or ord(character) == 127
        for character in value
    )


class NotificationRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        json_schema_extra={
            "example": {
                "title": "Deploy terminado",
                "body": "La versión 1.4.0 quedó disponible.",
                "source": "github-actions",
                "severity": "success",
                "link": "https://example.com/runs/123",
            }
        },
    )

    title: Title
    body: Body
    source: Source | None = None
    severity: Severity | None = None
    link: HttpUrl | None = None

    @field_validator("title", "source", "severity")
    @classmethod
    def single_line_fields_must_be_safe(cls, value: str | None) -> str | None:
        if value is not None and _contains_forbidden_control(value, allow_multiline=False):
            raise ValueError("control characters are not allowed")
        return value

    @field_validator("body")
    @classmethod
    def body_must_be_safe(cls, value: str) -> str:
        if _contains_forbidden_control(value, allow_multiline=True):
            raise ValueError("unsupported control character")
        return value


class DeliveredResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["delivered"] = "delivered"
    request_id: str
    provider: str
    provider_message_id: str


class ValidationIssue(BaseModel):
    field: str
    code: str


class ErrorBody(BaseModel):
    code: str
    message: str
    request_id: str
    details: list[ValidationIssue] | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


class ServiceInfoResponse(BaseModel):
    name: str
    version: str
    docs: str
    openapi: str
