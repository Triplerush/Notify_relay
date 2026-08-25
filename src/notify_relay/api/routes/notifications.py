import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from notify_relay.api.dependencies import enforce_rate_limit, get_send_notification
from notify_relay.api.schemas import DeliveredResponse, ErrorResponse, NotificationRequest
from notify_relay.application.send_notification import SendNotification
from notify_relay.domain.models import Notification
from notify_relay.infrastructure.security.api_key import AuthenticatedClient

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1", tags=["Notifications"])


@router.post(
    "/notifications",
    response_model=DeliveredResponse,
    summary="Deliver a notification",
    description=(
        "Validates and sends one notification synchronously to Telegram. "
        "A delivered response means Telegram accepted it, not that a human read it."
    ),
    responses={
        401: {"model": ErrorResponse, "description": "Missing or invalid API key."},
        422: {"model": ErrorResponse, "description": "Invalid payload or rendered message."},
        429: {"model": ErrorResponse, "description": "Local token bucket exhausted."},
        502: {"model": ErrorResponse, "description": "Telegram rejected the request."},
        503: {"model": ErrorResponse, "description": "Telegram unavailable or rate limited."},
        504: {"model": ErrorResponse, "description": "Telegram request timed out."},
    },
)
async def deliver_notification(
    payload: NotificationRequest,
    request: Request,
    response: Response,
    _client: Annotated[AuthenticatedClient, Depends(enforce_rate_limit)],
    use_case: Annotated[SendNotification, Depends(get_send_notification)],
) -> DeliveredResponse:
    notification = Notification(
        title=payload.title,
        body=payload.body,
        source=payload.source,
        severity=payload.severity,
        link=str(payload.link) if payload.link is not None else None,
    )
    receipt = await use_case.execute(notification)
    request_id = str(request.state.request_id)
    logger.info(
        "notification_delivery_succeeded",
        extra={
            "provider": receipt.provider,
            "source": notification.source,
            "severity": notification.severity,
        },
    )
    return DeliveredResponse(
        request_id=request_id,
        provider=receipt.provider,
        provider_message_id=receipt.message_id,
    )
