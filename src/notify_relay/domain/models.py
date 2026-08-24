from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Notification:
    title: str
    body: str
    source: str | None = None
    severity: str | None = None
    link: str | None = None


@dataclass(frozen=True, slots=True)
class DeliveryReceipt:
    provider: str
    message_id: str
