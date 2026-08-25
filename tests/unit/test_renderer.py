import pytest

from notify_relay.domain.exceptions import MessageTooLongError
from notify_relay.domain.models import Notification
from notify_relay.infrastructure.telegram.renderer import TelegramMessageRenderer


def test_renderer_escapes_dynamic_html_and_formats_metadata() -> None:
    renderer = TelegramMessageRenderer(max_visible_characters=4096)
    notification = Notification(
        title="<Deploy & done>",
        body="No ejecutar <script>alert('x')</script>",
        source="ci&cd",
        severity="success",
        link="https://example.com/run?a=1&b=2",
    )

    rendered = renderer.render(notification)

    assert rendered.parse_mode == "HTML"
    assert rendered.text.startswith("<b>✅ &lt;Deploy &amp; done&gt;</b>")
    assert "<script>" not in rendered.text
    assert "&lt;script&gt;" in rendered.text
    assert "ci&amp;cd" in rendered.text
    assert 'a=1&amp;b=2">Abrir enlace</a>' in rendered.text


def test_renderer_uses_generic_icon_for_free_form_severity() -> None:
    rendered = TelegramMessageRenderer(4096).render(
        Notification(title="Title", body="Body", severity="custom")
    )

    assert rendered.text.startswith("<b>🔔 Title</b>")


def test_renderer_rejects_message_above_visible_provider_limit() -> None:
    renderer = TelegramMessageRenderer(max_visible_characters=20)

    with pytest.raises(MessageTooLongError) as raised:
        renderer.render(Notification(title="Long title", body="Long body contents"))

    assert raised.value.maximum == 20
    assert raised.value.actual > 20
