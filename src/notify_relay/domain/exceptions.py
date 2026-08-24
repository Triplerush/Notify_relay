class NotificationDeliveryError(Exception):
    pass


class MessageTooLongError(NotificationDeliveryError):
    def __init__(self, *, actual: int, maximum: int) -> None:
        self.actual = actual
        self.maximum = maximum
        super().__init__("The rendered notification exceeds the provider limit")


class ProviderRejectedError(NotificationDeliveryError):
    def __init__(self, provider_code: str | None = None) -> None:
        self.provider_code = provider_code
        super().__init__("The provider rejected the notification")


class ProviderRateLimitedError(NotificationDeliveryError):
    def __init__(self, retry_after_seconds: int) -> None:
        self.retry_after_seconds = max(1, retry_after_seconds)
        super().__init__("The provider rate limit was reached")


class ProviderUnavailableError(NotificationDeliveryError):
    pass


class ProviderTimeoutError(NotificationDeliveryError):
    pass
