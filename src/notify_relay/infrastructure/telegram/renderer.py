from dataclasses import dataclass
from html import escape

from notify_relay.domain.exceptions import MessageTooLongError
from notify_relay.domain.models import Notification

_SEVERITY_ICONS = {
    "info": "ℹ️",
    "success": "✅",
    "warning": "⚠️",
    "error": "❌",
    "critical": "🚨",
}


@dataclass(frozen=True, slots=True)
class RenderedMessage:
    text: str
    parse_mode: str = "HTML"


class TelegramMessageRenderer:
    def __init__(self, max_visible_characters: int) -> None:
        self._max_visible_characters = max_visible_characters

    def render(self, notification: Notification) -> RenderedMessage:
        severity_key = (notification.severity or "").casefold()
        icon = _SEVERITY_ICONS.get(severity_key, "🔔")

        html_lines = [f"<b>{icon} {escape(notification.title)}</b>"]
        visible_lines = [f"{icon} {notification.title}"]

        if notification.source is not None:
            html_lines.append(f"<b>Fuente:</b> {escape(notification.source)}")
            visible_lines.append(f"Fuente: {notification.source}")
        if notification.severity is not None:
            html_lines.append(f"<b>Severidad:</b> {escape(notification.severity)}")
            visible_lines.append(f"Severidad: {notification.severity}")

        html_lines.extend(("", escape(notification.body)))
        visible_lines.extend(("", notification.body))

        if notification.link is not None:
            html_lines.extend(
                ("", f'<a href="{escape(notification.link, quote=True)}">Abrir enlace</a>')
            )
            visible_lines.extend(("", "Abrir enlace"))

        visible_length = len("\n".join(visible_lines))
        if visible_length > self._max_visible_characters:
            raise MessageTooLongError(
                actual=visible_length,
                maximum=self._max_visible_characters,
            )

        return RenderedMessage(text="\n".join(html_lines))
