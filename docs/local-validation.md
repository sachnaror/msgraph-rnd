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
