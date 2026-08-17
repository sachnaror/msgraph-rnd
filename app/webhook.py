from typing import Any

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Request, Response

from app.config import settings
from app.event_logger import log_event
from app.graph_client import GraphClient


router = APIRouter()


@router.post("/graph/webhook", include_in_schema=False)
async def receive_graph_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    validation_token: str | None = Query(default=None, alias="validationToken"),
) -> Response:
    if validation_token is not None:
        return Response(content=validation_token, media_type="text/plain")

    payload = await request.json()
    notifications = payload.get("value", [])
    log_event("webhook_received", notification_count=len(notifications), payload=payload)

    for notification in notifications:
        if notification.get("clientState") != settings.graph_client_state:
            raise HTTPException(status_code=403, detail="Invalid Graph client state")
        background_tasks.add_task(process_notification, notification)

    return Response(status_code=202)


async def process_notification(notification: dict[str, Any]) -> None:
    message_id = notification.get("resourceData", {}).get("id")
    if not message_id:
        log_event("notification_ignored", reason="No message id", notification=notification)
        return

    client = GraphClient(settings)
    message = await client.get_message(message_id)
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
        conversation_id=message.get("conversationId"),
        conversation_index=message.get("conversationIndex"),
        sender=message.get("from"),
        recipients=message.get("toRecipients"),
        subject=message.get("subject"),
        received_at=message.get("receivedDateTime"),
        attachments=attachments,
        downloaded_attachments=downloaded_attachments,
    )
