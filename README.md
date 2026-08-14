# XYZ Company Email-to-Underwriting Graph R&D

> **Status:** Discovery / R&D / Proof of Concept  
> **Purpose:** Validate Microsoft Graph as the email integration layer for an email-driven underwriting workflow before production implementation.

## 1. Project Summary

XYZ Company is exploring an email-first underwriting workflow where insurance agents can send questions, submissions, corrections, documents, status requests, bind requests, and follow-ups by email.

The system should:

1. Receive and preserve every email and attachment.
2. Identify who sent it.
3. Determine which business conversation it belongs to.
4. Understand what the sender wants.
5. Identify relevant insurance program(s).
6. Create or update underwriting work.
7. Ask for missing information when required.
8. Track the agent's reply back to the same conversation/submission.
9. Surface relevant information in the underwriting portal and, where applicable, the agent portal.

This repository is **not yet the production XYZ Company email service**. It is an R&D and test harness used to validate Microsoft Graph behaviour, conversation tracking, mailbox integration, and known edge cases.

---

## 2. GitHub Repository Description

**R&D POC for XYZ Company's email-first underwriting workflow using Microsoft Graph. Tests mailbox ingestion, attachments, conversation tracking, replies, webhooks, delta sync, and mapping email threads to appetite, submission, follow-up, and underwriting workflows.**

---

## 3. Business Context

An agent may send an email such as:

```text
Subject: Restaurant BOP

Do you write this risk?

Attachments:
- ACORD 125
- ACORD 185
```

The system may answer:

```text
Yes, this appears to fit our Restaurant BOP appetite.
```

The agent may later reply:

```text
Great. Please process it.
```

The same conversation may later continue:

```text
System: Please send the latest loss runs.
Agent: Attached.
System: Submission updated and checks re-run.
```

The application must preserve context across the entire exchange.

---

## 4. High-Level Architecture

```mermaid
flowchart TD
    A[Microsoft 365 Mailbox] --> B[Microsoft Graph]
    B --> C[Webhook / Change Notification]
    B --> D[Delta Sync / Recovery]
    C --> E[Graph Adapter]
    D --> E
    E --> F[Raw Email + Attachment Store]
    F --> G[Conversation Resolver]
    G --> H[Email Type / Subtype Classifier]
    H --> I[Workflow Router]
    I --> J[Appetite Flow]
    I --> K[Submission Flow]
    I --> L[Follow-up / Existing Submission Flow]
    J --> M[Underwriting Pipeline]
    K --> M
    L --> M
    M --> N[Question / Decision / Status]
    N --> B
    B --> O[Agent Email]
```

### Design principle

Microsoft Graph should be treated as the **email transport and mailbox integration layer**.

XYZ Company should own the **business conversation, package, submission, question, and underwriting state**.

---

## 5. Core Domain Model

A Microsoft email thread is not the same thing as an underwriting submission.

One business conversation can start as an appetite question, become a package, and later create multiple submissions.

```mermaid
flowchart LR
    C[XYZ Conversation] --> A[Appetite Inquiry]
    C --> P[Package]
    P --> S1[Property Submission]
    P --> S2[Liability Submission]
    P --> S3[Workers' Comp Submission]
    C --> Q[Question Bundles]
    C --> E[Email Messages]
```

Example:

```text
ARB-CONV-000123
├── Email 1: "Do you write this?"
├── Email 2: System response
├── Email 3: "Please process it"
├── Package PKG-001
├── Submission SUB-Property-001
├── Submission SUB-Liability-001
├── Email 4: Missing-info request
└── Email 5: Agent sends loss runs
```

---

## 6. Microsoft Graph Responsibilities

The Graph layer should eventually support:

- Authentication and authorization
- Reading monitored/shared mailbox messages
- Receiving change notifications
- Fetching complete email data
- Fetching attachments
- Sending email
- Reply / Reply All
- Preserving relevant message identifiers
- Subscription renewal
- Delta synchronization
- Retry / throttling handling
- Duplicate delivery protection
- Logging and observability

Suggested adapter interface:

```python
class EmailAdapter:
    def get_message(...): ...
    def get_attachments(...): ...
    def send_message(...): ...
    def reply(...): ...
    def reply_all(...): ...
    def sync_changes(...): ...
```

The rest of the underwriting application should not directly depend on Microsoft Graph details.

---

## 7. Message and Conversation Identifiers to Research

The POC must record and compare these fields for every message:

| Identifier | Why we care |
|---|---|
| Graph `id` | Identifies the Outlook message resource |
| Immutable Graph ID | More stable Outlook item identifier for persisted references |
| `internetMessageId` | Internet-level identifier for one specific email message |
| `conversationId` | Outlook/Exchange conversation grouping identifier |
| `conversationIndex` | Position of a message in an Exchange conversation |
| `Message-ID` | MIME message identifier |
| `In-Reply-To` | Indicates which message a reply is answering |
| `References` | Provides message ancestry for email threading |
| XYZ Conversation ID | Our own business-level identifier |
| Package ID | Package created from intake |
| Submission ID | Underwriting submission identifier |

### Important hypothesis to validate

Do **not** assume:

```text
Graph conversationId == XYZ Company submission
```

Preferred model:

```text
XYZ Conversation ID
        ↓
Many email messages
        ↓
Zero or one package
        ↓
Zero, one, or many submissions
```

---

## 8. Proposed Conversation Resolution Strategy

Initial hypothesis:

```mermaid
flowchart TD
    A[Incoming Email] --> B{Explicit XYZ reference?}
    B -- Yes --> Z[Resolve Conversation]
    B -- No --> C{Reply / References relationship?}
    C -- Yes --> Z
    C -- No --> D{Known Graph conversation?}
    D -- Yes --> Z
    D -- No --> E{Known agent + account + subject + time window?}
    E -- Strong match --> Z
    E -- Ambiguous --> F[Human Triage]
    E -- No match --> G[Create New Conversation]
```

No ambiguous match should silently mutate an existing submission.

---

## 9. Email Types and Subtypes

The final catalogue is owned by the product/domain track and will continue to evolve.

### 9.1 Appetite

| Subtype | Example |
|---|---|
| Direct question | "Do you write this?" |
| Class-code / eligibility | "Will you write class code X?" |
| State / territory | "Are you writing NY yet?" |
| Capacity / limits | "Can you do $5M excess?" |
| Program availability | "Do you have a BOP for restaurants?" |
| Multi-line appetite | "Can you write GL and Property?" |
| Indication request | "What would this roughly price at?" |
| Renewal look | "Renewing 3/1, would you look?" |
| Re-check after decline | "You declined this last year. Would you reconsider?" |

### 9.2 Submission Creation

| Subtype | Example |
|---|---|
| New business | New risk being submitted |
| Renewal | Existing policy coming up for renewal |
| Rewrite / re-marketing | Risk quoted elsewhere and returning |
| Resubmission after decline | Same risk with changed facts |
| Multi-line package | One email contains several programs |

### 9.3 Updating an Existing Submission

| Subtype | Example |
|---|---|
| Answering our questions | Agent supplies requested information |
| Unsolicited supplement | Extra document not requested |
| Document replacement | Corrected version of a document |
| Field correction | "Revenue should be $2.1M" |
| Scope change | "Add another location" |
| Loss run delivery | Agent sends loss history |
| Signed application returned | Signed version replaces unsigned one |
| Bind subjectivities returned | Conditions required before binding |

### 9.4 Interaction About an Existing Submission

| Subtype | Example |
|---|---|
| Status chase | "Any update?" |
| Deadline pressure | "Insured needs to bind Friday" |
| Underwriter question | Coverage / terms / exclusions question |
| Pricing pushback | "Can you sharpen this?" |
| Quote revision | Different limits or deductible |
| Bind request | "Please bind" |
| Withdrawal | "Client bound elsewhere" |

### 9.5 Ignore / Manual Triage

Examples:

- Out-of-office replies
- Marketing emails
- Unknown sender
- Ambiguous conversation match
- Unsupported or suspicious messages

---

## 10. Classification Approach

Recommended approach:

```mermaid
flowchart TD
    A[Incoming Email + Attachments + Conversation State] --> B[Common Intake Classifier]
    B --> C{Type / Subtype}
    C --> D[Appetite Analyzer]
    C --> E[Submission Analyzer]
    C --> F[Follow-up Analyzer]
    C --> G[Status / Existing Submission Analyzer]
    D --> H[Workflow Router]
    E --> H
    F --> H
    G --> H
```

### Why

Use one common classifier for broad routing, then specialized analyzers for different business flows.

This keeps the intake consistent while avoiding one oversized analyzer that must understand every underwriting workflow in a single prompt/model call.

---

## 11. ACORD Forms Relevant to Current Discovery

| Form | Purpose |
|---|---|
| ACORD 125 | Commercial Insurance Application / core applicant and account information |
| ACORD 126 | Commercial General Liability section |
| ACORD 127 | Business Auto section |
| ACORD 130 | Workers Compensation application |
| ACORD 140 | Commercial Property section |
| ACORD 160 | Business Owners / BOP section |
| ACORD 185 | Restaurant / Tavern supplement |

The exact forms used by XYZ Company must be confirmed during client discovery.

---

## 12. Loss Runs and Statement of Values

### Loss Runs

Loss runs are reports showing an insured's historical claims and losses, normally including claim dates, types, paid/reserved amounts, and status.

They are important because underwriters use prior loss history when assessing future risk.

### Statement of Values (SOV)

An SOV usually lists insured properties/locations and the values associated with buildings, contents, equipment, and other exposures.

Formats may vary heavily between brokers/carriers, so extraction needs to support non-standard spreadsheets and documents.

---

## 13. End-to-End Example

```mermaid
sequenceDiagram
    participant Agent
    participant Graph as Microsoft Graph
    participant App as XYZ Company
    participant UW as Underwriter

    Agent->>Graph: "Do you write restaurants?" + ACORD 125/185
    Graph->>App: Change notification
    App->>Graph: Fetch email + attachments
    App->>App: Persist + classify appetite inquiry
    App->>Agent: Appetite response

    Agent->>Graph: "Please process it"
    Graph->>App: New email notification
    App->>App: Resolve same XYZ conversation
    App->>App: Create/update package
    App->>UW: Proposed program / intake review

    App->>Agent: Request missing loss runs
    Agent->>Graph: "Attached" + loss runs
    Graph->>App: New email notification
    App->>App: Resolve same conversation/submission
    App->>App: Update fields/documents and re-run checks
```

---

## 14. Graph R&D Test Matrix

Every scenario should record:

- Graph `id`
- Immutable ID
- `internetMessageId`
- `conversationId`
- `conversationIndex`
- MIME threading headers when available
- sender / recipients
- subject
- received time
- attachments
- mapped XYZ conversation ID
- mapped package/submission IDs
- result
- unexpected behaviour

### Minimum tests

- [ ] Normal reply
- [ ] Reply All
- [ ] Forward
- [ ] Subject changed
- [ ] Message moved between folders
- [ ] Same subject reused in a new email
- [ ] New email about an existing insured
- [ ] Follow-up days/weeks later
- [ ] Agent sends requested attachment
- [ ] Agent sends unsolicited attachment
- [ ] Corrected document replacement
- [ ] Multiple ACORD forms in one PDF
- [ ] Multi-program email
- [ ] Status request
- [ ] Bind request
- [ ] Withdrawal
- [ ] Out-of-office response
- [ ] Unknown sender
- [ ] Duplicate webhook notification
- [ ] Temporary webhook outage
- [ ] Delta-sync recovery
- [ ] Shared mailbox behaviour
- [ ] Multiple recipients / CC
- [ ] High-volume burst

---

## 15. Graph POC Scope

The first POC should prove only:

```text
Authenticate
→ Monitor mailbox
→ Receive webhook
→ Fetch message
→ Download attachments
→ Store identifiers
→ Send/reply
→ Receive agent reply
→ Correlate it to the same XYZ conversation
→ Recover missed changes with delta sync
```

Do not build full underwriting AI before this is reliable.

Suggested first stack:

- Python
- FastAPI
- Microsoft Graph REST API / SDK
- PostgreSQL or SQLite for R&D
- Structured logging
- Docker

---

## 16. Webhook and Delta Strategy

```mermaid
flowchart LR
    M[Mailbox Change] --> W[Webhook]
    W --> P[Immediate Processing]

    R[Recovery / Reconciliation] --> D[Delta Query]
    D --> P
```

Working assumption:

- **Webhook:** low-latency notification path
- **Delta:** reconciliation/recovery path

Both require R&D and production hardening.

---

## 17. Reliability Requirements

The integration should eventually support:

- Persist-before-process
- Idempotent event handling
- Duplicate notification detection
- Retry with backoff
- Graph throttling handling
- Subscription renewal
- Lifecycle notification handling
- Delta reconciliation
- Dead-letter / failed-event visibility
- Audit logs
- Human triage for ambiguity

---

## 18. Security and Identity

Agent identity affects how much automation can occur.

Current concept:

```text
Rostered / verified agent
    → Full permitted automation

Recognized agency domain only
    → Limited automatic response

Unknown sender
    → Manual triage
```

Important principle:

An email address alone must not automatically grant agency-level portal visibility.

Production R&D must cover:

- Entra app registration
- Delegated vs application permissions
- Shared mailbox access
- `Mail.Read` / `Mail.ReadWrite` / `Mail.Send`
- Admin consent
- Least privilege
- Mailbox scoping
- Certificate vs client secret
- Secret rotation
- Token lifecycle
- Auditability

---

## 19. Microsoft Graph Cost / Licensing Research

Current hypothesis to validate for the client's tenant:

- Standard Outlook mail operations in Microsoft Graph are generally standard Graph APIs and are not expected to require the special Microsoft Graph metered API model.
- Microsoft maintains a separate list of Graph APIs/services that are explicitly metered.
- The application will still have costs such as Microsoft 365/Exchange licensing, Azure compute, storage, observability, and AI/document processing.
- Graph throttling and service limits still apply even when an API is not separately metered.

Before production, confirm:

- XYZ Company Microsoft 365 / Exchange licensing
- Shared mailbox licensing model
- Required permissions
- Tenant policies
- Azure hosting requirements
- Expected agent/message volume
- Any Graph API used that appears on Microsoft's current metered API list

---

## 20. Key Open Questions

### Client / Workflow

- Does the agent send directly to a dedicated intake mailbox?
- Does the underwriter forward email to the intake mailbox?
- Does XYZ Company monitor all agent-to-underwriter email?
- Can agents submit directly in XYZ Company's agent portal?
- Do underwriters want to stay entirely inside Outlook?
- Can the existing Outlook add-in be reused?
- What does XYZ Company's current agent portal expose for integration?
- Which workflows must be supported in V1?
- What is the expected daily email/submission volume?
- What is the target acknowledgement/response SLA?

### Conversation Tracking

- Can Graph `conversationId` be trusted for every scenario we care about?
- What happens when the subject changes?
- What happens on Forward?
- What happens across shared mailboxes?
- What happens on Reply All?
- How stable are IDs when messages move folders?
- Which MIME headers are accessible and reliable?
- How do we associate a brand-new email with an existing submission?
- How long should conversation matching remain active?
- How should a closed submission behave when an old thread receives a reply?
- How should one conversation map to multiple submissions?

### Classification

- Can one email contain multiple intents?
- How should conditional intents be represented?
- What confidence threshold sends work to manual triage?
- How do we distinguish "answering our question" from unsolicited information?
- How do we treat a bind request safely?
- How do we detect out-of-office messages?

### Documents

- Which ACORD forms are required by program?
- How are stapled/multi-form PDFs split?
- How are corrected documents versioned?
- Which source wins when values conflict?
- How are loss runs extracted from varying formats?
- How are SOV spreadsheets/tables extracted?

### Portal Integration

- Is the agent portal submission-capable?
- What APIs/webhooks are available?
- Can email-origin submissions also become visible in the agent portal?
- Can an agent answer an email-origin question through the portal?
- Can portal-origin questions be answered through email?
- What should be the single source of truth for question state?

---

## 21. Known Challenges

1. Email content is highly unstructured.
2. An ACORD attachment does not automatically mean "new submission."
3. One email can represent multiple programs.
4. One business conversation can create multiple submissions.
5. Agents may start with an appetite question and later convert it into a submission.
6. Replies such as "Attached" contain almost no standalone business context.
7. Existing Power Automate flows do not expose all threading/control needed by the target design.
8. Email and portal answers must update the same underlying question.
9. Document replacements must supersede earlier documents without losing history.
10. Bind requests and other high-impact actions cannot be silently misclassified.
11. Unknown or ambiguous senders must not accidentally receive privileged automation.
12. We do not yet have full visibility into XYZ Company's actual portal/workflow.

---

## 22. Team Responsibilities

### Clayton Karges — Client Discovery / Engagement

- Drive client conversations
- Understand XYZ Company's current workflow
- Understand their agent and underwriting portals
- Clarify integration options
- Obtain program/rule/document requirements
- Resolve open client-side product questions

### Mayur — Product / Domain Requirements

- Define email types and subtypes
- Define process required for every type/subtype
- Define underwriting/business workflow expectations
- Maintain product/domain requirements
- Research comparable market solutions
- Coordinate requirements across technical workstreams

### Soumya Patnaik — Document & Content Intelligence

- R&D for loss runs
- R&D for Statement of Values
- ACORD/document extraction
- Email/content analyzers
- Program/document routing support
- AI-assisted underwriting content understanding

### Sachin Arora — Microsoft Graph R&D

- Microsoft Graph setup requirements
- Entra authentication / permission research
- Shared mailbox integration
- Graph API cost/licensing research
- Webhooks and change notifications
- Delta synchronization
- Email/message identifier research
- Conversation/reply correlation testing
- Send/reply behaviour
- Graph integration architecture
- R&D documentation and test harness

---

## 23. Recommended Work Order

```mermaid
flowchart LR
    A[Document assumptions + open questions] --> B[Set up Graph test tenant/app]
    B --> C[Build Graph email test harness]
    C --> D[Capture all IDs and headers]
    D --> E[Test normal conversation]
    E --> F[Test edge cases]
    F --> G[Map Mayur's types/subtypes to tests]
    G --> H[Document findings]
    H --> I[Architecture decision]
    I --> J[Production implementation planning]
```

### Immediate priorities

**Graph track**
1. Setup and permission research
2. Basic mailbox receive/send POC
3. Conversation identifier experiments
4. Webhook + delta test
5. Cost/licensing findings
6. Security findings
7. Edge-case matrix

**Product track**
1. Finalize email type/subtype catalogue
2. Define expected process and mutations
3. Define manual-review cases

**Extraction track**
1. Gather sample loss runs/SOVs
2. Test extraction approaches
3. Define normalized output models

**Client track**
1. Inspect XYZ Company current workflow
2. Inspect agent portal
3. Confirm mailbox topology and M365 constraints
4. Confirm V1 scope

---

## 24. Definition of Success for Graph R&D

Graph R&D is successful when we can demonstrate:

```text
Agent sends appetite email + documents
        ↓
System stores everything
        ↓
System replies
        ↓
Agent says "please process it"
        ↓
System resolves same XYZ conversation
        ↓
System asks for missing information
        ↓
Agent replies "attached"
        ↓
System resolves same submission
        ↓
Previous documents/context remain available
```

And we understand what happens when the normal email thread is changed, forwarded, moved, duplicated, delayed, or otherwise disrupted.

---

## 25. Non-Goals for This R&D Repository

For now this repo is **not** intended to:

- implement XYZ Company's final production system
- finalize all underwriting rules
- replace the existing underwriting portal
- implement every analyzer
- implement full rating
- provide production-grade agent portal integration
- assume final mailbox topology
- assume final security/licensing model

---

## 26. Repository Structure Proposal

```text
.
├── README.md
├── docs/
│   ├── graph-identifiers.md
│   ├── graph-setup.md
│   ├── graph-cost-licensing.md
│   ├── graph-security.md
│   ├── conversation-tests.md
│   ├── email-type-test-matrix.md
│   ├── findings.md
│   └── open-questions.md
├── app/
│   ├── main.py
│   ├── graph/
│   │   ├── auth.py
│   │   ├── client.py
│   │   ├── subscriptions.py
│   │   ├── messages.py
│   │   └── delta.py
│   ├── conversation/
│   │   └── resolver.py
│   └── storage/
│       └── models.py
├── tests/
│   ├── test_basic_reply.py
│   ├── test_reply_all.py
│   ├── test_changed_subject.py
│   ├── test_forward.py
│   ├── test_attachment_followup.py
│   ├── test_duplicate_notification.py
│   └── test_delta_recovery.py
├── samples/
│   └── README.md
├── .env.example
├── pyproject.toml
└── docker-compose.yml
```

---

## 27. Suggested Initial GitHub Issues

### Issue 1 — Document Microsoft Graph Message & Conversation Identity

Research and test:

- Graph message ID
- immutable IDs
- `internetMessageId`
- `conversationId`
- `conversationIndex`
- MIME threading headers
- mapping to XYZ conversation IDs

**Outcome:** written findings plus an identifier matrix from real test emails.

### Issue 2 — Build Microsoft Graph Email Threading Test Harness

Build a small POC that:

- authenticates
- monitors a test mailbox
- receives notifications
- fetches complete emails
- downloads attachments
- records identifiers
- sends replies
- captures subsequent replies

**Outcome:** repeatable R&D environment, not production code.

### Issue 3 — Pressure-Test Graph Against Email Types and Subtypes

Use the product email catalogue to test:

- appetite → submission transition
- missing information
- attachment follow-ups
- replacements
- status chases
- bind requests
- subject changes
- forwards
- delayed replies
- multi-program conversations

**Outcome:** identify which scenarios Graph handles directly and which require XYZ-level conversation logic.

---

## 28. Decision Log

Use this section as the project evolves.

| Date | Decision | Reason | Owner |
|---|---|---|---|
| TBD | Microsoft Graph evaluated as primary production email adapter | Better email control and metadata than current Power Automate path | Team |
| TBD | XYZ Company owns business conversation ID | Avoid tying underwriting identity to one Microsoft identifier | Team |
| TBD | Webhook + delta recovery | Low latency plus reconciliation | Graph R&D |
| TBD | Classifier + specialized analyzers | Cleaner routing and maintainability | AI/Product |

---

## 29. Findings Log

Add findings here as experiments are completed.

### Example format

```text
Experiment:
Reply with unchanged subject

Expected:
Same business conversation.

Observed:
Graph conversationId = ...
internetMessageId = ...
In-Reply-To = ...

Decision:
...
```

---

## 30. References

Keep current official documentation links here as the R&D progresses:

- Microsoft Graph overview
- Outlook mail API
- Message resource
- Immutable identifiers
- Change notifications
- Webhook delivery
- Delta query for messages
- Graph throttling
- Graph permissions
- Microsoft Graph metered APIs and services
- ACORD forms catalogue

Use current Microsoft and ACORD documentation rather than relying on assumptions because Graph capabilities, API limits, and form versions can change.

---

## 31. Working Principle

> **Document → Hypothesis → POC Test → Findings → Architecture Decision → Production Plan**

The objective of this repository is to reduce uncertainty before the production design is locked.
