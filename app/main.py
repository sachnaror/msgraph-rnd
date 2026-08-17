from datetime import datetime, timedelta, timezone

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from app.config import settings
from app.event_logger import configure_logging, log_event
from app.graph_client import GraphClient
from app.webhook import router as webhook_router


class ReplyRequest(BaseModel):
    message_id: str
    comment: str


class SubscriptionRequest(BaseModel):
    subscription_id: str | None = None


app = FastAPI(title="Microsoft Graph Email Webhook R&D POC")
app.include_router(webhook_router)


@app.on_event("startup")
async def configure_application() -> None:
    configure_logging()
    settings.attachment_directory.mkdir(parents=True, exist_ok=True)
    log_event("application_started", mailbox=settings.graph_mailbox)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/graph/messages")
async def list_messages() -> list[dict]:
    return await GraphClient(settings).list_messages()


@app.post("/graph/reply")
async def reply_to_message(request: ReplyRequest) -> dict[str, str]:
    await GraphClient(settings).reply(request.message_id, request.comment)
    log_event("reply_sent", message_id=request.message_id)
    return {"status": "sent"}


@app.post("/graph/subscriptions")
async def create_or_renew_subscription(request: SubscriptionRequest) -> dict:
    expiration_datetime = (datetime.now(timezone.utc) + timedelta(hours=48)).isoformat()
    client = GraphClient(settings)
    if request.subscription_id:
        subscription = await client.renew_subscription(request.subscription_id, expiration_datetime)
        event = "subscription_renewed"
    else:
        subscription = await client.create_subscription(expiration_datetime)
        event = "subscription_created"
    log_event(event, subscription=subscription)
    return subscription


@app.post("/graph/delta")
async def sync_delta(delta_link: str | None = None) -> dict:
    try:
        result = await GraphClient(settings).delta_messages(delta_link)
    except Exception as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    log_event("delta_sync_completed", response=result)
    return result
