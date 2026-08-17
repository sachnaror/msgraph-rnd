# Microsoft Graph R&D Memory Context

Last updated: 2026-08-18

## Current State

This repo is a no-database FastAPI POC for Microsoft Graph email webhook research. The app is scoped to local validation and R&D before any NextAmp production integration.

The current implementation:

- Starts a FastAPI app from `app.main:app`.
- Loads required settings from `.env` through `app/config.py`.
- Provides `GET /health`, returning `{"status":"ok"}`.
- Provides `POST /graph/webhook` with Microsoft Graph validation-token support.
- Validates `clientState` before processing real webhook notifications.
- Fetches the Graph message, raw MIME body, and non-inline attachments for real notifications.
- Logs Graph identifiers and MIME threading headers to `logs/graph-events.jsonl`.
- Uses `Prefer: IdType="ImmutableId"` on Graph calls.

## Current Milestone

The POC is locally validated and ready for the first live Microsoft Graph integration pass. Do not redesign the app before live testing unless a real failure proves it is necessary.

Next milestone:

```text
Admin credentials + permissions
    ↓
Public HTTPS tunnel
    ↓
Token acquisition
    ↓
Read mailbox messages
    ↓
Create/renew subscription
    ↓
Graph notification arrives
    ↓
FastAPI receives webhook
    ↓
Fetch full email
    ↓
Fetch attachments
    ↓
Log identifiers
    ↓
Reply/send through Graph
    ↓
Receive user reply/forward
    ↓
Compare conversation identifiers
```

## Admin/Environment Checklist For Live Testing

From Microsoft 365 / Entra admin:

- `AZURE_TENANT_ID`
- `AZURE_CLIENT_ID`
- `AZURE_CLIENT_SECRET` and secret expiry date
- Confirm app-only Microsoft Graph Application permissions with admin consent:
  - `Mail.Read`
  - `Mail.ReadWrite`
  - `Mail.Send`
- Confirm the app can access `GRAPH_MAILBOX`, e.g. `uw-intake@nextamp.com`.
- Preferably restrict app access to only the POC/test mailbox.
- Confirm the mailbox can receive external email from the user's personal email address.
- Confirm attachments from the personal sender will not be blocked/quarantined during testing.

Provided locally/by the team:

- `GRAPH_WEBHOOK_URL`, a real public HTTPS tunnel URL ending in `/graph/webhook`.
- `GRAPH_CLIENT_STATE`, a long random secret value.
- A personal email account to send test emails, replies, reply-all messages, forwards, and attachments.

Live Graph should not be called with placeholder values.

## Live Success Criteria

The live pass is successful when:

- MSAL token acquisition succeeds.
- `GET /graph/messages` returns mailbox messages.
- Subscription creation/renewal returns `subscriptionId`, `expirationDateTime`, `resource`, `notificationUrl`, and `clientState`.
- Microsoft Graph notification reaches the public tunnel.
- FastAPI receives the notification.
- The app fetches the full email.
- The app fetches attachment metadata and non-inline attachment content.
- Structured JSONL logs include:
  - `graph_id`
  - `immutable_id`
  - `internetMessageId`
  - `conversationId`
  - `conversationIndex`
  - `sender`
  - `recipients`
  - `subject`
  - `receivedDateTime` / `received_at`
  - `attachments`
  - MIME `Message-ID`
  - MIME `In-Reply-To`
  - MIME `References`

## Live Conversation Scenarios To Test

Use the user's personal email address against `GRAPH_MAILBOX`:

- New inbound email with no attachment.
- New inbound email with at least one attachment.
- App/agent reply through Graph.
- User reply from personal email.
- User reply-all, if recipients exist.
- User forward.
- User forward with attachment.

For each stage, compare:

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

## Verified Locally

On 2026-08-17, dependencies were installed into `.venv` after sandbox network escalation was approved.

Local server:

```bash
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Health check:

```bash
curl -i http://127.0.0.1:8000/health
```

Observed:

```text
HTTP/1.1 200 OK
content-type: application/json

{"status":"ok"}
```

Graph validation-token handshake, without calling Microsoft Graph:

```bash
curl -i -X POST "http://127.0.0.1:8000/graph/webhook?validationToken=test123"
```

Observed:

```text
HTTP/1.1 200 OK
content-type: text/plain; charset=utf-8

test123
```

## Feature Iteration Log

### Iteration 1: Scaffold

Created the R&D FastAPI surface and Graph client abstraction:

- `app/main.py`
- `app/config.py`
- `app/graph_client.py`
- `app/webhook.py`
- `app/event_logger.py`
- `requirements.txt`
- `.env.example`

### Iteration 2: Webhook Contract

Added Graph webhook validation-token handling. The endpoint returns the `validationToken` query value as a plain-text response and does not call Graph during validation.

### Iteration 3: Message Correlation Logging

Updated webhook notification processing to fetch raw MIME and log:

- Graph `id`
- `internetMessageId`
- MIME `Message-ID`
- MIME `In-Reply-To`
- MIME `References`
- `conversationId`
- `conversationIndex`

This is the key evidence set for reply-correlation experiments.

### Iteration 4: Local Runtime Verification

Installed runtime dependencies into `.venv`, started Uvicorn locally, verified `/health`, and verified Graph's validation-token handshake without calling Graph.

### Iteration 5: Persistent Context Files

Added this human-readable memory file, added `.context/msgraph-rnd.context` for fast state reload, and linked both from `README.md`.

### Iteration 6: Local Mocked Validation Suite

Added `pytest` coverage for local-only behavior without real Graph calls:

- Health endpoint.
- Graph validation-token echo.
- Normal mocked notification processing.
- Correlation and MIME header logging.
- Duplicate notification suppression.
- Malformed payload safe handling.
- Mocked non-inline attachment download path.
- Mocked outbound reply path.

Added minimal webhook hardening for duplicate notifications and malformed payloads. Added `docs/local-validation.md` with exact local, mocked, tunnel, and live Graph commands.

### Iteration 7: TestClient httpx2 Warning Fix

Added `httpx2` to `requirements.txt` and reran the local suite. The Starlette/FastAPI TestClient warning about current `httpx` usage is resolved. The remaining warnings are FastAPI `on_event` lifespan deprecation warnings.

### Iteration 8: Live Milestone Context

Recorded the live-readiness milestone, admin checklist, success criteria, and conversation-correlation scenarios so future sessions can resume without re-reading chat history.

## Next Useful Iterations

- Add a small command or script for local contract verification if repeated manual checks become useful.
- Once real Graph credentials are available, test token acquisition and `GET /graph/messages`.
- Create a real subscription only after `GRAPH_WEBHOOK_URL` points to a public HTTPS tunnel.
- Send personal-email test scenarios and compare Graph IDs with MIME headers in `logs/graph-events.jsonl`.

## Operating Notes

- Do not commit `.env`.
- Do not commit downloaded attachments or JSONL event logs.
- The webhook validation-token path must remain independent from Graph credentials and outbound Graph calls.
- Append each new feature loop to both this file and `.context/msgraph-rnd.context`.
