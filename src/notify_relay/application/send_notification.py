from notify_relay.domain.models import DeliveryReceipt, Notification
from notify_relay.domain.ports import NotificationSender


class SendNotification:
    def __init__(self, sender: NotificationSender) -> None:
        self._sender = sender

    async def execute(self, notification: Notification) -> DeliveryReceipt:
        return await self._sender.send(notification)
