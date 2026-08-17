from email import message_from_bytes
from typing import Any

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Request, Response
from starlette.requests import ClientDisconnect

from app.config import settings
from app.event_logger import log_event
from app.graph_client import GraphClient


router = APIRouter()
_processed_notification_keys: set[tuple[str | None, str | None, str | None, str | None]] = set()


def _notification_key(notification: dict[str, Any]) -> tuple[str | None, str | None, str | None, str | None]:
    resource_data = notification.get("resourceData") or {}
    return (
        notification.get("subscriptionId"),
        notification.get("changeType"),
        notification.get("resource"),
        resource_data.get("id"),
    )


@router.post("/graph/webhook", include_in_schema=False)
async def receive_graph_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    validation_token: str | None = Query(default=None, alias="validationToken"),
) -> Response:
    if validation_token is not None:
        return Response(content=validation_token, media_type="text/plain")

    try:
        payload = await request.json()
    except (ValueError, ClientDisconnect) as error:
        log_event("webhook_invalid_payload", reason=str(error))
        return Response(status_code=202)

    if not isinstance(payload, dict):
        log_event("webhook_invalid_payload", reason="Payload is not a JSON object", payload=payload)
        return Response(status_code=202)

    notifications = payload.get("value", [])
    if not isinstance(notifications, list):
        log_event("webhook_invalid_payload", reason="Payload value is not a list", payload=payload)
        return Response(status_code=202)

    log_event("webhook_received", notification_count=len(notifications), payload=payload)

    for notification in notifications:
        if not isinstance(notification, dict):
            log_event("notification_ignored", reason="Notification is not a JSON object", notification=notification)
            continue
        if notification.get("clientState") != settings.graph_client_state:
            raise HTTPException(status_code=403, detail="Invalid Graph client state")
        notification_key = _notification_key(notification)
        if notification_key in _processed_notification_keys:
            log_event("notification_duplicate_ignored", notification=notification)
            continue
        _processed_notification_keys.add(notification_key)
        background_tasks.add_task(process_notification, notification)

    return Response(status_code=202)


async def process_notification(notification: dict[str, Any]) -> None:
    message_id = notification.get("resourceData", {}).get("id")
    if not message_id:
        log_event("notification_ignored", reason="No message id", notification=notification)
        return

    client = GraphClient(settings)
    message = await client.get_message(message_id)
    mime_message = message_from_bytes(await client.get_message_mime(message_id))
    attachments = await client.get_attachments(message_id) if message.get("hasAttachments") else []
    downloaded_attachments = []
    for attachment in attachments:
        if attachment.get("isInline"):
            continue
        destination = await client.download_attachment(message_id, attachment["id"], attachment.get("name", "attachment"))
        downloaded_attachments.append(str(destination))

    log_event(
        "message_received",
        graph_id=message.get("id"),
        immutable_id=message.get("id"),
        internet_message_id=message.get("internetMessageId"),
        message_id_header=mime_message.get("Message-ID"),
        in_reply_to=mime_message.get("In-Reply-To"),
        references=mime_message.get("References"),
        conversation_id=message.get("conversationId"),
        conversation_index=message.get("conversationIndex"),
        sender=message.get("from"),
        recipients=message.get("toRecipients"),
        subject=message.get("subject"),
        received_at=message.get("receivedDateTime"),
        attachments=attachments,
        downloaded_attachments=downloaded_attachments,
    )
