import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
import app.main as main_module
import app.webhook as webhook_module


class MockGraphClient:
    messages_seen: list[str] = []
    downloads_seen: list[tuple[str, str, str]] = []
    replies_seen: list[tuple[str, str]] = []

    def __init__(self, mocked_settings):
        self.settings = mocked_settings

    async def get_message(self, message_id: str) -> dict:
        self.messages_seen.append(message_id)
        return {
            "id": "graph-message-1",
            "internetMessageId": "<internet-message-1@example.test>",
            "conversationId": "conversation-1",
            "conversationIndex": "conversation-index-1",
            "from": {"emailAddress": {"address": "sender@example.test"}},
            "toRecipients": [{"emailAddress": {"address": "recipient@example.test"}}],
            "subject": "Mock Graph notification",
            "receivedDateTime": "2026-08-18T08:00:00Z",
            "hasAttachments": True,
        }

    async def get_message_mime(self, message_id: str) -> bytes:
        return (
            b"Message-ID: <mime-message-1@example.test>\r\n"
            b"In-Reply-To: <previous-message@example.test>\r\n"
            b"References: <root-message@example.test> <previous-message@example.test>\r\n"
            b"Subject: Mock Graph notification\r\n"
            b"\r\n"
            b"Body"
        )

    async def get_attachments(self, message_id: str) -> list[dict]:
        return [
            {
                "id": "attachment-1",
                "name": "quote.pdf",
                "contentType": "application/pdf",
                "size": 1234,
                "isInline": False,
            },
            {
                "id": "attachment-inline",
                "name": "logo.png",
                "contentType": "image/png",
                "size": 456,
                "isInline": True,
            },
        ]

    async def download_attachment(self, message_id: str, attachment_id: str, filename: str) -> Path:
        self.downloads_seen.append((message_id, attachment_id, filename))
        destination = self.settings.attachment_directory / message_id / filename
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(b"mock attachment content")
        return destination

    async def reply(self, message_id: str, comment: str) -> None:
        self.replies_seen.append((message_id, comment))


def notification_payload(message_id: str = "graph-message-1") -> dict:
    return {
        "value": [
            {
                "subscriptionId": "subscription-1",
                "changeType": "created",
                "resource": "users/test/mailFolders('Inbox')/messages",
                "clientState": settings.graph_client_state,
                "resourceData": {"id": message_id},
            }
        ]
    }


def read_events(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def reset_mock_client() -> None:
    MockGraphClient.messages_seen = []
    MockGraphClient.downloads_seen = []
    MockGraphClient.replies_seen = []


def test_health_returns_ok() -> None:
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_validation_token_returns_raw_plain_text() -> None:
    with TestClient(app) as client:
        response = client.post("/graph/webhook?validationToken=test-token")

    assert response.status_code == 200
    assert response.text == "test-token"
    assert response.headers["content-type"].startswith("text/plain")


def test_normal_notification_logs_message_correlation_and_attachments(monkeypatch, tmp_path) -> None:
    reset_mock_client()
    webhook_module._processed_notification_keys.clear()
    object.__setattr__(settings, "event_log_path", tmp_path / "graph-events.jsonl")
    object.__setattr__(settings, "attachment_directory", tmp_path / "attachments")
    monkeypatch.setattr(webhook_module, "GraphClient", MockGraphClient)

    with TestClient(app) as client:
        response = client.post("/graph/webhook", json=notification_payload())

    assert response.status_code == 202
    assert MockGraphClient.messages_seen == ["graph-message-1"]
    assert MockGraphClient.downloads_seen == [("graph-message-1", "attachment-1", "quote.pdf")]

    message_events = [event for event in read_events(settings.event_log_path) if event["event"] == "message_received"]
    assert len(message_events) == 1
    event = message_events[0]
    assert event["graph_id"] == "graph-message-1"
    assert event["immutable_id"] == "graph-message-1"
    assert event["internet_message_id"] == "<internet-message-1@example.test>"
    assert event["conversation_id"] == "conversation-1"
    assert event["conversation_index"] == "conversation-index-1"
    assert event["message_id_header"] == "<mime-message-1@example.test>"
    assert event["in_reply_to"] == "<previous-message@example.test>"
    assert event["references"] == "<root-message@example.test> <previous-message@example.test>"
    assert event["sender"]["emailAddress"]["address"] == "sender@example.test"
    assert event["recipients"][0]["emailAddress"]["address"] == "recipient@example.test"
    assert event["subject"] == "Mock Graph notification"
    assert event["received_at"] == "2026-08-18T08:00:00Z"
    assert event["attachments"][0]["id"] == "attachment-1"
    assert event["attachments"][1]["isInline"] is True
    assert len(event["downloaded_attachments"]) == 1


def test_duplicate_notification_is_not_processed_twice(monkeypatch, tmp_path) -> None:
    reset_mock_client()
    webhook_module._processed_notification_keys.clear()
    object.__setattr__(settings, "event_log_path", tmp_path / "graph-events.jsonl")
    object.__setattr__(settings, "attachment_directory", tmp_path / "attachments")
    monkeypatch.setattr(webhook_module, "GraphClient", MockGraphClient)

    with TestClient(app) as client:
        first_response = client.post("/graph/webhook", json=notification_payload())
        second_response = client.post("/graph/webhook", json=notification_payload())

    assert first_response.status_code == 202
    assert second_response.status_code == 202
    assert MockGraphClient.messages_seen == ["graph-message-1"]
    events = read_events(settings.event_log_path)
    assert [event["event"] for event in events].count("message_received") == 1
    assert [event["event"] for event in events].count("notification_duplicate_ignored") == 1


def test_malformed_payloads_return_safe_response(tmp_path) -> None:
    webhook_module._processed_notification_keys.clear()
    object.__setattr__(settings, "event_log_path", tmp_path / "graph-events.jsonl")

    with TestClient(app) as client:
        invalid_json_response = client.post(
            "/graph/webhook",
            content="{",
            headers={"content-type": "application/json"},
        )
        non_object_response = client.post("/graph/webhook", json=["not", "an", "object"])
        invalid_value_response = client.post("/graph/webhook", json={"value": "not-a-list"})

    assert invalid_json_response.status_code == 202
    assert non_object_response.status_code == 202
    assert invalid_value_response.status_code == 202
    events = read_events(settings.event_log_path)
    assert [event["event"] for event in events].count("webhook_invalid_payload") == 3


def test_invalid_client_state_returns_403() -> None:
    webhook_module._processed_notification_keys.clear()
    payload = notification_payload()
    payload["value"][0]["clientState"] = "wrong"

    with TestClient(app) as client:
        response = client.post("/graph/webhook", json=payload)

    assert response.status_code == 403


def test_reply_endpoint_uses_mocked_graph_client(monkeypatch, tmp_path) -> None:
    reset_mock_client()
    object.__setattr__(settings, "event_log_path", tmp_path / "graph-events.jsonl")
    monkeypatch.setattr(main_module, "GraphClient", MockGraphClient)

    with TestClient(app) as client:
        response = client.post("/graph/reply", json={"message_id": "graph-message-1", "comment": "Thanks"})

    assert response.status_code == 200
    assert response.json() == {"status": "sent"}
    assert MockGraphClient.replies_seen == [("graph-message-1", "Thanks")]
    events = read_events(settings.event_log_path)
    assert any(event["event"] == "reply_sent" and event["message_id"] == "graph-message-1" for event in events)
