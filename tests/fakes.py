from notify_relay.domain.models import DeliveryReceipt, Notification


class FakeNotificationSender:
    def __init__(self) -> None:
        self.calls: list[Notification] = []
        self.error: Exception | None = None
        self.receipt = DeliveryReceipt(provider="telegram", message_id="42")

    async def send(self, notification: Notification) -> DeliveryReceipt:
        self.calls.append(notification)
        if self.error is not None:
            raise self.error
        return self.receipt
