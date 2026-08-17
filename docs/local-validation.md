# Local Validation Guide

Last updated: 2026-08-18

## Boundaries

Local validation:

- Starts the FastAPI app.
- Exercises `/health`.
- Exercises the Microsoft Graph webhook validation-token handshake.
- Exercises normal webhook notification behavior using mocked Graph data.
- Exercises attachment download behavior using mocked attachment metadata/content.
- Exercises outbound reply behavior using mocked Graph responses.
- Does not acquire Microsoft Graph tokens.
- Does not call Microsoft Graph.

Live Graph integration:

- Requires real Microsoft Entra tenant/client credentials.
- Requires application permissions and admin consent.
- Requires a real mailbox.
- Requires a public HTTPS webhook URL for subscription validation.
- Is not covered by the mocked local suite.

## Current Live Milestone

The local mocked suite is complete. The next milestone is live Graph validation with real admin-provided credentials, mailbox access, and a public HTTPS tunnel.

Admin must provide or confirm:

- `AZURE_TENANT_ID`
- `AZURE_CLIENT_ID`
- `AZURE_CLIENT_SECRET` and secret expiry date
- Microsoft Graph Application permissions with admin consent:
  - `Mail.Read`
  - `Mail.ReadWrite`
  - `Mail.Send`
- App access to `GRAPH_MAILBOX`, ideally restricted to the POC/test mailbox.
- External mail delivery from the user's personal email address to `GRAPH_MAILBOX`.
- Attachment delivery is not blocked/quarantined for the planned test files.

The team/user must provide:

- `GRAPH_WEBHOOK_URL`, a public HTTPS tunnel URL ending in `/graph/webhook`.
- `GRAPH_CLIENT_STATE`, a long random secret.
- Personal email test messages, replies, reply-all messages, forwards, and attachments.

Live success criteria:

- Graph notification arrives.
- FastAPI receives it.
- Full email can be fetched.
- Attachments can be fetched.
- Identifiers are logged in structured JSONL.
- Conversation identifiers can be compared across original email, app reply, user reply, reply-all, and forwards.

## Setup

```bash
cd /Users/homesachin/Desktop/zoneone/msgraph-rnd
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Start the App

Use port `8000` normally:

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

If `8000` is already in use, choose another port:

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```

## Browser URLs

```text
http://127.0.0.1:8000/health
http://127.0.0.1:8000/docs
http://127.0.0.1:8000/openapi.json
```

The webhook endpoint is POST-only, so use `curl`, Swagger UI, or an API client for validation-token checks.

## Local HTTP Checks

```bash
curl -i http://127.0.0.1:8000/health
curl -i -X POST "http://127.0.0.1:8000/graph/webhook?validationToken=test-token"
```

Expected health response:

```text
HTTP/1.1 200 OK
content-type: application/json

{"status":"ok"}
```

Expected validation-token response:

```text
HTTP/1.1 200 OK
content-type: text/plain; charset=utf-8

test-token
```

## Local Mocked Test Suite

```bash
source .venv/bin/activate
pytest -q
python -m compileall app tests
```

The suite verifies:

- `GET /health` returns HTTP 200 and `{"status":"ok"}`.
- `POST /graph/webhook?validationToken=test-token` returns raw `test-token` as `text/plain`.
- Normal Graph notification payloads are processed with mocked Graph message data.
- Event logs include Graph message id, immutable id, `internetMessageId`, `conversationId`, `conversationIndex`, MIME `Message-ID`, `In-Reply-To`, `References`, sender, recipients, subject, received timestamp, and attachment metadata.
- Duplicate notifications are ignored after first processing.
- Malformed payloads return a safe accepted response and do not crash the app.
- Non-inline attachment download behavior is exercised with mocked content.
- Outbound reply behavior is exercised with mocked Graph responses.

## Public Tunnel Check

Only run this when `GRAPH_WEBHOOK_URL` is a real HTTPS tunnel URL ending in `/graph/webhook` and the local app is reachable through that tunnel:

```bash
python -c "from app.config import settings; print(settings.graph_webhook_url)"
curl -i -X POST "$(python -c 'from app.config import settings; print(settings.graph_webhook_url)')?validationToken=test-token"
```

Expected tunnel response:

```text
HTTP/1.1 200 OK
content-type: text/plain; charset=utf-8

test-token
```

## Live Graph Checks

Do not run live Graph checks with placeholder credentials. Once real credentials are configured and approved for this POC, validate in this order:

```bash
curl -i http://127.0.0.1:8000/health
curl -i -X POST "http://127.0.0.1:8000/graph/webhook?validationToken=test-token"
curl -i http://127.0.0.1:8000/graph/messages
```

Create or renew Graph subscriptions only after the tunnel URL has passed the public validation-token check.

Expected subscription fields:

```text
subscriptionId
expirationDateTime
resource
notificationUrl
clientState
```

Expected logged identifier fields:

```text
graph_id
immutable_id
internetMessageId
conversationId
conversationIndex
sender
recipients
subject
receivedDateTime / received_at
attachments
Message-ID
In-Reply-To
References
```

Conversation correlation table to fill after live messages arrive:

```text
Field                 Email 1        Agent Reply       User Reply/Forward
Graph id
Immutable ID
internetMessageId
conversationId
conversationIndex
Message-ID
In-Reply-To
References
Subject
```
