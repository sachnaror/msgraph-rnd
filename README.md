# Microsoft Graph Email Webhook R&D POC

> **Scope:** Microsoft Graph email webhook proof of concept only
> **Status:** R&D / Local validation
> **Database:** Not required
> **Production integration:** Not included in this repo

## Current Scaffold

The initial no-database FastAPI implementation is in `app/`. It reads settings from the gitignored `.env`, writes JSONL events to `logs/graph-events.jsonl`, and downloads non-inline attachments to `tmp/attachments/`.

Persistent R&D context lives in `docs/memory-context.md` and `.context/msgraph-rnd.context`. Update both after each feature iteration so future work can resume from the latest verified state.

Start it locally:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Validate the webhook contract before using Graph:

```bash
curl http://localhost:8000/health
curl -X POST "http://localhost:8000/graph/webhook?validationToken=test123"
```

Run the local mocked validation suite:

```bash
source .venv/bin/activate
pytest -q
python -m compileall app tests
```

The local suite does not call Microsoft Graph. It covers health, validation-token echo, normal mocked Graph notifications, correlation logging, duplicate notification handling, malformed payload handling, mocked attachment downloads, and mocked outbound replies.

For the latest validation commands and local-vs-live boundary, see `docs/local-validation.md`.

Before contacting Microsoft Graph, replace the placeholder IDs and secret in `.env`, set `GRAPH_WEBHOOK_URL` to the HTTPS tunnel URL, and replace `GRAPH_CLIENT_STATE` with a long random value.

Current milestone: local mocked validation is complete. The next pass requires real admin-provided Entra credentials, Graph Application permissions/admin consent, app access to the test mailbox, external email/attachment delivery allowed, and a public HTTPS tunnel. The live pass should validate token acquisition, mailbox reads, subscription creation, webhook receipt, full email fetch, attachment fetch, JSONL identifier logging, Graph reply/send, and conversation correlation across personal-email replies/forwards.

## 1. Objective

The objective of this POC is to validate the Microsoft Graph email flow before integrating it into the existing NextAmp application.

The POC should prove that we can:

- Authenticate to Microsoft Graph using app-only permissions.
- Read messages from a test/intake mailbox.
- Receive Graph webhook/change notifications.
- Fetch the full email after receiving the webhook.
- Fetch attachments.
- Log message and conversation identifiers.
- Send/reply to emails through Microsoft Graph.
- Receive the next reply and compare identifiers.
- Test conversation/thread behaviour across normal and edge-case scenarios.
- Move the working webhook flow later to NextAmp's existing cloud-hosted webhook.

This POC does **not** include:

- Database persistence.
- Copilot or Claude agents.
- Email classification/analyzers.
- Underwriting workflows.
- Submission creation.
- Production deployment architecture.
- New cloud infrastructure provisioning.

The immediate milestone is:

```text
Authenticate
    ↓
Read email
    ↓
Webhook
    ↓
Fetch full email
    ↓
Fetch attachments
    ↓
Log identifiers
    ↓
Reply
    ↓
Receive reply
    ↓
Compare identifiers
```

## 2. Prerequisites

Before starting, get the following from IT/Admin:

- Microsoft Entra Tenant ID.
- Application / Client ID.
- Client secret.
- Single-tenant Entra App Registration.
- Microsoft Graph Application permissions with admin consent:
  - `Mail.Read`
  - `Mail.ReadWrite`
  - `Mail.Send`
- Test/intake mailbox, e.g. `uw-intake@nextamp.com`.
- Test user/mailbox, e.g. `sarora@nextamp.com`.
- Optional second test mailbox, e.g. `agent-test@nextamp.com`.
- Permission to test with an external sender such as Gmail.
- App access restricted to designated POC/test mailbox(es).

## 3. Suggested Project Structure

```text
msgraph-rnd/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── config.py
│   ├── graph_client.py
│   └── webhook.py
├── logs/
│   └── .gitkeep
├── .env
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## 4. Recommended Python Stack

- Python 3.11+
- FastAPI
- Uvicorn
- MSAL
- httpx
- python-dotenv
- ngrok or equivalent secure HTTPS tunnel

Example `requirements.txt`:

```text
fastapi
uvicorn[standard]
msal
httpx
python-dotenv
```

Install dependencies:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Windows:

```bash
.venv\Scripts\activate
pip install -r requirements.txt
```

## 5. Environment Variables

Create `.env.example`:

```env
AZURE_TENANT_ID=
AZURE_CLIENT_ID=
AZURE_CLIENT_SECRET=

GRAPH_MAILBOX=uw-intake@nextamp.com
GRAPH_WEBHOOK_URL=https://xxxxx.ngrok.app/graph/webhook
GRAPH_CLIENT_STATE=change-this-random-value
```

Create local `.env`:

```bash
cp .env.example .env
```

Suggested `.gitignore`:

```gitignore
.env
.venv/
__pycache__/
*.pyc
logs/*.json
logs/*.log
.DS_Store
```

Never commit the real `.env`.

## 6. Phase 1 — Verify Graph Authentication

Use app-only authentication with:

- Tenant ID
- Client ID
- Client Secret

Request a token for:

```text
https://graph.microsoft.com/.default
```

Success criterion:

```text
Token acquired successfully
```

Do not proceed to webhooks until authentication works.

## 7. Phase 2 — Read One Email Manually

Before testing the webhook, confirm the app can read the intake mailbox.

Typical Graph request:

```http
GET https://graph.microsoft.com/v1.0/users/{mailbox}/messages
```

Fetch a few recent messages and log:

```text
id
internetMessageId
conversationId
conversationIndex
subject
sender
receivedDateTime
```

Where possible, request/use immutable message IDs for comparison testing.

Expected flow:

```text
Graph API
    ↓
Read test mailbox
    ↓
Fetch message
    ↓
Print/log identifiers
```

## 8. Phase 3 — Start the FastAPI App

Run:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Verify:

```text
http://localhost:8000
```

Recommended health endpoint:

```http
GET /health
```

Expected response:

```json
{
  "status": "ok"
}
```

## 9. Phase 4 — Expose FastAPI Through a Tunnel

Example with ngrok:

```bash
ngrok http 8000
```

Example:

```text
Forwarding
https://xxxxx.ngrok.app
    ->
http://localhost:8000
```

Webhook URL:

```text
https://xxxxx.ngrok.app/graph/webhook
```

Important:

```text
Laptop ON
+ FastAPI running
+ tunnel running
=
local webhook works
```

If the laptop or tunnel stops, Graph cannot reach the local webhook.

## 10. Phase 5 — Implement the Graph Webhook

Create:

```http
POST /graph/webhook
```

The endpoint must handle:

### A. Microsoft validation handshake

Graph sends a `validationToken`.

Expected:

```text
Graph
    ↓
POST /graph/webhook?validationToken=abc123
    ↓
FastAPI
    ↓
200 OK
abc123
```

Return the token as plain text.

### B. Change notifications

When Graph sends a notification:

1. Log the webhook payload.
2. Extract the message reference/resource.
3. Call Graph to fetch the actual message.
4. Do not treat the webhook payload as the complete email.

## 11. Phase 6 — Create the Graph Subscription

Conceptually:

```text
Mailbox
    ↓
Microsoft Graph subscription
    ↓
notificationUrl
    ↓
https://xxxxx.ngrok.app/graph/webhook
```

Log:

```text
subscriptionId
expirationDateTime
resource
notificationUrl
clientState
```

The subscription expires, so renewal behaviour should be tested later.

## 12. Phase 7 — Send the First Test Email

Test path:

```text
Gmail / agent-test mailbox
        ↓
uw-intake@nextamp.com
        ↓
Microsoft 365
        ↓
Microsoft Graph
        ↓
Webhook
        ↓
FastAPI
```

Example:

```text
Subject: Restaurant BOP Test

Do you write restaurants?

Attachments:
ACORD125.pdf
RestaurantSupplement.pdf
```

Success criteria:

- Graph notification arrives.
- FastAPI receives it.
- Full email can be fetched.
- Attachments can be fetched.
- Identifiers are logged.

## 13. Phase 8 — Fetch the Full Email

After the webhook notification, fetch the full message using Graph.

Log:

```text
graph_id
immutable_id
internetMessageId
conversationId
conversationIndex
sender
recipients
subject
receivedDateTime
attachments
```

Where useful, also inspect MIME threading headers:

```text
Message-ID
In-Reply-To
References
```

The main R&D goal is to understand which identifiers remain useful across replies, forwards, subject changes, and other scenarios.

## 14. Logging Strategy — No Database

This POC does not require PostgreSQL, SQLite, or any other database.

Use structured logs only.

Example JSON:

```json
{
  "event": "message_received",
  "graph_id": "AQMk...",
  "internet_message_id": "<abc@example.com>",
  "conversation_id": "AAQk...",
  "conversation_index": "Ad...",
  "sender": "agent@example.com",
  "subject": "Restaurant BOP Test",
  "received_at": "2026-08-17T10:00:00Z",
  "attachments": [
    "ACORD125.pdf",
    "RestaurantSupplement.pdf"
  ]
}
```

Suggested outputs:

```text
Console logs
and/or
logs/graph-events.jsonl
```

The real application already has its own database and container architecture.

## 15. Phase 9 — Test Graph Reply

Example:

```text
Agent:
"Do you write restaurants?"

        ↓

Microsoft Graph
        ↓

FastAPI POC
        ↓

Graph reply

        ↓

Agent receives:
"Yes, we write this program."
```

The purpose is to confirm:

- Graph can send/reply.
- The reply appears correctly in Outlook.
- The next incoming reply can be associated with the previous exchange.

## 16. Phase 10 — Test Conversation Correlation

Agent replies:

```text
Great, please process it.
```

Capture all identifiers again.

Compare:

| Field | Email 1 | Agent Reply | Same / Changed? |
|---|---|---|---|
| Graph `id` | | | |
| Immutable ID | | | |
| `internetMessageId` | | | |
| `conversationId` | | | |
| `conversationIndex` | | | |
| `In-Reply-To` | | | |
| `References` | | | |
| Subject | | | |

This comparison is one of the most important outputs of the R&D.

## 17. Core Business Test Scenario

Use this sequence first:

```text
EMAIL 1

Agent:
"Do you write restaurants?"

Attachments:
ACORD 125
Supplement

        ↓

SYSTEM REPLY

"Yes, we write this program."

        ↓

EMAIL 2

Agent:
"Great, please process it."

        ↓

SYSTEM REPLY

"Please provide the latest loss runs."

        ↓

EMAIL 3

Agent:
"Attached."

Attachment:
LossRuns.pdf
```

For every message, record:

```text
Graph id
Immutable id
internetMessageId
conversationId
conversationIndex
In-Reply-To
References
subject
sender
attachments
```

The POC should answer:

```text
Can these messages be reliably recognized as one email conversation?
```

Do not implement the actual NextAmp submission mapping yet.

## 18. Edge-Case Test Matrix

### Email threading

- [ ] Normal Reply
- [ ] Reply All
- [ ] Forward
- [ ] Change subject before replying
- [ ] Same subject in a completely new email
- [ ] Reply after several days
- [ ] Add CC recipient

### Attachments

- [ ] Email with no attachment
- [ ] One PDF attachment
- [ ] Multiple attachments
- [ ] Loss-run PDF
- [ ] ACORD attachment
- [ ] Replacement/corrected attachment

### Sender scenarios

- [ ] Internal NextAmp test mailbox
- [ ] Shared mailbox
- [ ] Gmail external sender
- [ ] Unknown sender

### Graph behaviour

- [ ] Duplicate webhook notification
- [ ] Subscription renewal
- [ ] Folder movement
- [ ] Immutable ID behaviour
- [ ] Missed webhook
- [ ] Delta recovery

## 19. Delta Query Test

Target model:

```text
Normal case

Email
    ↓
Graph webhook
    ↓
Process immediately


Recovery case

Webhook missed
    ↓
Graph delta query
    ↓
Discover missed change
    ↓
Fetch message
```

For this POC, no database is required for the delta token.

Use either:

- memory during a test session, or
- a temporary local file.

Production persistence is outside this repo.

## 20. Useful Commands

Create virtual environment:

```bash
python -m venv .venv
```

Activate on macOS/Linux:

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Run FastAPI:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Health check:

```bash
curl http://localhost:8000/health
```

Start ngrok:

```bash
ngrok http 8000
```

Local webhook validation test:

```bash
curl -X POST "http://localhost:8000/graph/webhook?validationToken=test123"
```

Expected response:

```text
test123
```

Optional:

```bash
pip freeze > requirements.txt
```

## 21. Recommended Run Order

```text
1. Get Tenant ID / Client ID / Client Secret
2. Confirm Graph permissions + admin consent
3. Verify app-only token
4. Read one mailbox message manually
5. Start FastAPI
6. Start HTTPS tunnel
7. Validate /graph/webhook
8. Create Graph subscription
9. Send test email
10. Receive webhook
11. Fetch full message
12. Fetch attachments
13. Log all identifiers
14. Send Graph reply
15. Receive agent reply
16. Compare identifiers
17. Test edge cases
18. Test delta recovery
19. Document findings
20. Point Graph to existing NextAmp cloud webhook
```

Do not move to classifiers, Copilot, Claude, or underwriting workflows before steps 1–18 are understood.

## 22. Definition of Done

The R&D POC is successful when this works:

```text
Test email arrives
    ↓
Graph webhook fires
    ↓
FastAPI receives notification
    ↓
Full email is fetched
    ↓
Attachments are fetched
    ↓
Message identifiers are logged
    ↓
Reply is sent through Graph
    ↓
Agent replies
    ↓
Second webhook fires
    ↓
Identifiers are compared
```

And we have documented behaviour for:

- Reply
- Reply All
- Forward
- Subject changes
- External sender
- Attachments
- Message moves
- Duplicate notifications
- Missed notifications / delta recovery

## 23. Findings to Document

| Test | Expected | Observed | Result | Notes |
|---|---|---|---|---|
| Normal reply | Same conversation | TBD | TBD | |
| Reply All | Same conversation | TBD | TBD | |
| Subject change | Determine behaviour | TBD | TBD | |
| Forward | Determine behaviour | TBD | TBD | |
| Folder move | Immutable ID remains useful | TBD | TBD | |
| Gmail sender | Webhook + reply works | TBD | TBD | |
| Missed webhook | Delta recovers message | TBD | TBD | |

## 24. Move to Existing Cloud Webhook

After local validation:

```text
Local FastAPI
    +
HTTPS tunnel
        ↓
POC proven
        ↓
Deploy / integrate same webhook logic
into existing NextAmp cloud environment
        ↓
Update Graph subscription notification URL
        ↓
Client tests independently
```

At that point:

```text
Developer laptop OFF
        ↓
No impact on client testing
```

The existing NextAmp application repo already contains the database, containers, and production application architecture.

Actual implementation should happen there after the Graph R&D findings are accepted.

## 25. Out of Scope

This repo should not yet implement:

- PostgreSQL
- SQLite
- Production persistence
- Copilot agents
- Claude agents
- LLM classifiers
- Appetite analyzer
- Submission analyzer
- Conversation business model
- Underwriting workflow
- Rating
- Agent portal integration
- New Azure infrastructure

## 26. Final POC Principle

> **Keep the POC small: prove Microsoft Graph email transport, webhook delivery, identifiers, attachments, reply behaviour, and recovery first.**

Build an R&D POC to validate Microsoft Graph email integration, including webhook notifications, message/attachment retrieval, replies, and conversation identifiers.

The goal is to understand and document Graph’s behavior across real email scenarios before integrating it into the main application.
