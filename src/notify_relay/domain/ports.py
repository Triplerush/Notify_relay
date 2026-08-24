from typing import Protocol

from notify_relay.domain.models import DeliveryReceipt, Notification


class NotificationSender(Protocol):
    async def send(self, notification: Notification) -> DeliveryReceipt: ...
