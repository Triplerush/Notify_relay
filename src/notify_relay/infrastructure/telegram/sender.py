import httpx

from notify_relay.config.settings import NotificationSettings, TelegramSettings
from notify_relay.domain.exceptions import (
    ProviderRateLimitedError,
    ProviderRejectedError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from notify_relay.domain.models import DeliveryReceipt, Notification
from notify_relay.infrastructure.telegram.renderer import TelegramMessageRenderer


class TelegramNotificationSender:
    def __init__(
        self,
        *,
        settings: TelegramSettings,
        notification_settings: NotificationSettings,
        renderer: TelegramMessageRenderer,
        client: httpx.AsyncClient,
    ) -> None:
        token = settings.bot_token.get_secret_value()
        base_url = str(settings.api_base_url).rstrip("/")
        self._endpoint = f"{base_url}/bot{token}/sendMessage"
        self._chat_id = settings.chat_id
        self._disable_web_page_preview = notification_settings.disable_web_page_preview
        self._renderer = renderer
        self._client = client

    async def send(self, notification: Notification) -> DeliveryReceipt:
        rendered = self._renderer.render(notification)
        payload: dict[str, object] = {
            "chat_id": self._chat_id,
            "text": rendered.text,
            "parse_mode": rendered.parse_mode,
            "disable_web_page_preview": self._disable_web_page_preview,
        }
        try:
            response = await self._client.post(self._endpoint, json=payload)
        except httpx.TimeoutException as error:
            raise ProviderTimeoutError from error
        except httpx.RequestError as error:
            raise ProviderUnavailableError from error

        response_data = self._read_response(response)
        provider_code = self._provider_code(response, response_data)

        if response.status_code == 429 or provider_code == "429":
            raise ProviderRateLimitedError(self._retry_after(response_data))
        if response.status_code >= 500:
            raise ProviderUnavailableError
        if response.status_code != 200 or response_data.get("ok") is not True:
            raise ProviderRejectedError(provider_code=provider_code)

        result = response_data.get("result")
        if not isinstance(result, dict):
            raise ProviderUnavailableError
        message_id = result.get("message_id")
        if not isinstance(message_id, (int, str)) or isinstance(message_id, bool):
            raise ProviderUnavailableError
        return DeliveryReceipt(provider="telegram", message_id=str(message_id))

    @staticmethod
    def _read_response(response: httpx.Response) -> dict[str, object]:
        try:
            data = response.json()
        except ValueError as error:
            raise ProviderUnavailableError from error
        if not isinstance(data, dict):
            raise ProviderUnavailableError
        return data

    @staticmethod
    def _provider_code(
        response: httpx.Response,
        response_data: dict[str, object],
    ) -> str:
        error_code = response_data.get("error_code")
        if isinstance(error_code, (int, str)) and not isinstance(error_code, bool):
            return str(error_code)
        return str(response.status_code)

    @staticmethod
    def _retry_after(response_data: dict[str, object]) -> int:
        parameters = response_data.get("parameters")
        if isinstance(parameters, dict):
            retry_after = parameters.get("retry_after")
            if isinstance(retry_after, int) and not isinstance(retry_after, bool):
                return max(1, retry_after)
        return 1
