# Workflow Automation Engine

A configurable backend service that turns unstructured inbound requests (web forms, emails, support messages) into clean, structured records and delivers them to your CRM or ERP, with optional human approval in Telegram.

Every business process is a row in the database: its own LLM prompt, its own extraction fields, its own delivery target. Supporting a new industry means creating a new workflow through the API, not changing code.

## The problem

Someone on your team reads each incoming request, copies the name, contact and topic into the CRM, and decides how urgent it is. It is slow, inconsistent and easy to forget.

## How it works

```
Request text
   |  POST /ingest/{workflow}
   v
Deduplication (SHA-256)  ->  duplicate? return the previous result, no LLM call
   v
LLM extraction (prompt + fields from the workflow config, strict JSON, schema-validated)
   v
Needs approval? --yes-->  Telegram card to a manager: Approve / Reject
   | no                                   | Approve
   v                                      v
Signed webhook to your CRM (retries with exponential backoff)
   v
Audit trail: extraction result, token usage, every delivery attempt
```

## Screenshots

**1. A new request arrives in Telegram.** The AI has already pulled out the name, contact, topic and urgency. The manager approves or rejects it with one tap.

<img width="667" height="921" alt="Знімок екрана 2026-12-18 131514 – копія" src="https://github.com/user-attachments/assets/289ac5d0-0dec-4ffe-94b4-d60fad576953" />


**2. The approved record reaches the client's system.** The data arrives as a clean, structured message, signed so the receiving system can verify it came from this service.

<img width="1593" height="439" alt="Знімок екрана 2026-12-18 132425 – копія" src="https://github.com/user-attachments/assets/d37fd7e4-f40b-4829-b065-5b5fd1e87b88" />


**3. Automated tests.** They cover request intake, duplicate detection, delivery with retries, and the approve/reject flow.

<img width="1140" height="880" alt="Знімок екрана 2026-12-18 134412" src="https://github.com/user-attachments/assets/f0d66dce-ea59-472e-8c51-d43b2314e705" />


## Features

- **Workflow-driven.** Prompt, extraction schema, webhook URL, secret and approval rule are stored in PostgreSQL and editable through the API.
- **Structured output.** The model is asked for JSON and the response is validated against a Pydantic model built dynamically from the workflow schema. Unexpected keys are rejected.
- **Deduplication.** SHA-256 of the whitespace-normalized text, enforced by a `UNIQUE (workflow_id, content_hash)` constraint, so concurrent identical requests cannot create duplicates or spend tokens twice.
- **Reliable delivery.** Outbound webhooks are signed with HMAC-SHA256, carry an `Idempotency-Key`, and retry on 408/425/429/5xx with exponential backoff and jitter. Each attempt is logged.
- **Human-in-the-loop.** Optional Approve/Reject step in Telegram. Decisions are atomic (double clicks and concurrent managers are safe), and only the configured chat is authorized.
- **Cost visibility.** Prompt and completion tokens are stored per request. Mock and real usage are reported separately in `/stats`.
- **Offline development.** `MOCK_LLM=true` runs the whole pipeline and the test suite without internet or an API key.
- **Safe by default.** API key authentication, SSRF protection for webhook URLs, secrets never returned by the API, migrations only through Alembic.
- **Self-healing.** Items stuck in `processing` or `delivering` after a crash are marked `failed` on startup and can be retried manually.

## Example use cases

Each use case is one `POST /workflows` call. The `extraction_schema` maps field names to `string`, `number`, `integer` or `boolean`.

### 1. Clinic: appointment requests

```json
{
  "slug": "clinic-appointments",
  "name": "Clinic appointment requests",
  "system_prompt": "You extract appointment requests for a medical clinic. patient_name: full name. phone: phone number as written. specialty: one of therapist, dentist, cardiologist, other. preferred_time: when the patient wants to come, as written. urgency: high if symptoms are described as acute or the patient says urgent, otherwise normal. reason: one short sentence. Use an empty string if a value is absent.",
  "extraction_schema": {
    "patient_name": "string",
    "phone": "string",
    "specialty": "string",
    "preferred_time": "string",
    "urgency": "string",
    "reason": "string"
  },
  "require_approval": true,
  "webhook_url": "https://crm.example.com/hooks/appointments"
}
```

Input: *"Hi, I'm Laura Bennett, 555-0142. I need a dentist, a tooth has been hurting since yesterday, ideally tomorrow morning."*

### 2. E-commerce: support tickets

```json
{
  "slug": "shop-support",
  "name": "Online store support tickets",
  "system_prompt": "You triage support messages for an online store. customer_name: name if given. order_number: order id if mentioned. issue_type: one of delivery, refund, damaged_item, product_question, other. requested_action: what the customer wants in a few words. urgency: high if the customer is angry or threatens a chargeback, otherwise normal. Use an empty string if a value is absent.",
  "extraction_schema": {
    "customer_name": "string",
    "order_number": "string",
    "issue_type": "string",
    "requested_action": "string",
    "urgency": "string"
  },
  "require_approval": false,
  "webhook_url": "https://helpdesk.example.com/api/tickets"
}
```

With `require_approval: false`, tickets go straight to the helpdesk and the manager only sees them there.

### 3. Law firm: new client inquiries

```json
{
  "slug": "law-intake",
  "name": "Law firm intake",
  "system_prompt": "You summarize new client inquiries for a law firm. client_name: full name. contact: phone or email as written. matter_type: one of employment, family, real_estate, business, criminal, other. deadline_mentioned: any date or deadline from the text, as written. summary: two sentences at most. Use an empty string if a value is absent.",
  "extraction_schema": {
    "client_name": "string",
    "contact": "string",
    "matter_type": "string",
    "deadline_mentioned": "string",
    "summary": "string"
  },
  "require_approval": true,
  "webhook_url": "https://practice.example.com/api/leads"
}
```

> **Sensitive data.** Medical and legal text should not be sent to a free-tier LLM plan, because the provider may use free-tier content to improve its products. Use a paid plan with no-training terms or a self-hosted model for real client data.

## Tech stack

Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2.0 (async, asyncpg), PostgreSQL, Alembic, httpx, aiogram 3, pytest.

## Architecture

```
app/
  api/            HTTP routes only: parsing, auth, status codes
  services/       Business logic: ingest, extraction, delivery, approval, maintenance
  integrations/   External systems: LLM clients (Gemini, mock), signed webhook client, Telegram
  repositories/   All SQL lives here
  models/         SQLAlchemy models
  schemas/        Pydantic request/response models
  core/           Settings, security, exceptions, URL guard
migrations/       Alembic migrations
tests/            Integration tests against a real PostgreSQL
```

Data model: `workflow_configs` -> `incoming_items` -> `processing_results` and `delivery_logs`. Every LLM attempt and every delivery attempt is a separate row, so the full history is auditable.

Item statuses: `processing`, `pending_approval`, `approved`, `rejected`, `delivering`, `delivered`, `failed`.

## Quick start

Requirements: Python 3.12+, PostgreSQL 15+.

```bash
git clone https://github.com/t1muxx/workflow-automation-engine.git
cd workflow-automation-engine
python -m venv venv
# Windows PowerShell: .\venv\Scripts\Activate.ps1      macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env     # Windows: copy .env.example .env
```

Edit `.env` (set `API_KEY` to a long random string and the `POSTGRES_*` values), create the database and run migrations:

```bash
psql -U postgres -c "CREATE DATABASE workflow_engine;"
alembic upgrade head
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs, click **Authorize** and paste your `API_KEY`. With the default `MOCK_LLM=true` extracted values are placeholders, which is enough to explore the full flow offline.

### Real LLM

```env
MOCK_LLM=false
LLM_PROVIDER=gemini
LLM_API_KEY=your-key
LLM_DEFAULT_MODEL=a-flash-lite-class-model
```

Use the model id shown in Google AI Studio. Small "lite" models are enough for extraction.

### Telegram approvals

1. Create a bot with @BotFather and copy the token.
2. Send any message to your bot, then open `https://api.telegram.org/bot<TOKEN>/getUpdates` and copy `chat.id`.
3. Add both to `.env`:

```env
TELEGRAM_BOT_TOKEN=...
TELEGRAM_MANAGER_CHAT_ID=123456789
```

Set `require_approval: true` on a workflow. New requests will arrive as a card with Approve and Reject buttons.

## API overview

All endpoints except `/health*` require the `X-API-Key` header.

| Method | Path | Purpose |
|---|---|---|
| GET | `/health`, `/health/db` | Liveness and readiness |
| POST | `/workflows` | Create a workflow |
| GET | `/workflows`, `/workflows/{slug}` | List / read workflows |
| PATCH | `/workflows/{slug}` | Update prompt, schema, webhook, approval rule |
| POST | `/ingest/{slug}` | Submit a request (201 new, 200 duplicate) |
| GET | `/items`, `/items/{id}` | List items; full detail with results and deliveries |
| POST | `/items/{id}/retry` | Re-send a failed delivery |
| GET | `/stats` | Items by status, token usage, delivery counts |

Submit a request:

```json
POST /ingest/clinic-appointments
{"content": "Hi, I'm Laura Bennett, 555-0142. I need a dentist...", "source": "web-form"}
```

## Webhook contract

The receiver gets a JSON body:

```json
{
  "item_id": "6c45ae77-becf-45b1-8ad3-cfe3edd1ec9f",
  "workflow": "clinic-appointments",
  "source": "web-form",
  "metadata": {},
  "data": { "patient_name": "Laura Bennett", "phone": "555-0142" }
}
```

Headers: `X-Webhook-Timestamp`, `X-Webhook-Signature` (`sha256=<hex>`, HMAC over `"<timestamp>.<raw body>"`) and `Idempotency-Key` (the item id, so your system can safely ignore a repeated delivery).

Verification example:

```python
import hashlib, hmac, time

def verify(secret: str, timestamp: str, body: bytes, signature: str, tolerance: int = 300) -> bool:
    if abs(time.time() - int(timestamp)) > tolerance:
        return False
    mac = hmac.new(secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256)
    return hmac.compare_digest(f"sha256={mac.hexdigest()}", signature)
```

## Configuration

| Variable | Default | Description |
|---|---|---|
| `API_KEY` | required | Key for the `X-API-Key` header (16+ characters) |
| `POSTGRES_HOST/PORT/USER/PASSWORD/DB` | localhost / 5432 / required | Database connection |
| `MOCK_LLM` | `true` | Use the offline mock instead of a real model |
| `LLM_PROVIDER` | `gemini` | Currently implemented: `gemini` |
| `LLM_API_KEY` | empty | Required when `MOCK_LLM=false` |
| `LLM_DEFAULT_MODEL` | `gemini-2.5-flash` | Overridable per workflow via `llm_model` |
| `LLM_TIMEOUT_SECONDS`, `LLM_MAX_RETRIES`, `LLM_BACKOFF_BASE_SECONDS` | 30 / 4 / 1.0 | LLM resilience |
| `WEBHOOK_TIMEOUT_SECONDS`, `WEBHOOK_MAX_ATTEMPTS`, `WEBHOOK_BACKOFF_BASE_SECONDS` | 10 / 4 / 1.0 | Delivery resilience |
| `ALLOW_PRIVATE_WEBHOOKS` | `false` | Allow webhooks to private/loopback addresses (local development only) |
| `STUCK_ITEM_TIMEOUT_MINUTES` | `10` | Age after which `processing`/`delivering` items are failed on startup |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_MANAGER_CHAT_ID` | unset | Enable the approval flow |

## Tests

Tests run against a separate PostgreSQL database and never touch your working data. The suite refuses to start unless the database name ends with `_test`.

```bash
psql -U postgres -c "CREATE DATABASE workflow_engine_test;"
# apply migrations to the test database (set POSTGRES_DB for this command only)
POSTGRES_DB=workflow_engine_test alembic upgrade head
pytest -v
```

On Windows PowerShell set `$env:POSTGRES_DB="workflow_engine_test"` before `alembic upgrade head`, then `Remove-Item Env:POSTGRES_DB`.

The suite covers authentication, workflow CRUD, ingestion and deduplication (including that the LLM is called once), signed webhook delivery, retry after failure, approve/reject races and SSRF blocking.

## Design decisions

- **Commit before the LLM call.** A request is persisted before the model is called, so a crash never loses input and the database connection is not held during slow network calls.
- **Atomic state transitions.** `UPDATE ... WHERE status = ...` claims an item for delivery or approval, so only one worker or one click wins.
- **Constraints in the database.** Deduplication, value ranges and foreign keys are enforced by PostgreSQL, not only by application code.
- **Retry only what can succeed.** Timeouts, 429 and 5xx are retried; other 4xx responses are recorded immediately.
- **SSRF defense in two layers.** Webhook URLs are validated when saved and DNS is re-resolved and checked at delivery time. Redirects are not followed.

## Known limitations and roadmap

- Background work (`BackgroundTasks`) runs inside the API process. A production setup should move delivery to a queue with a worker (outbox pattern).
- One shared API key. Per-organization keys are planned.
- `webhook_secret` is stored in plain text; application-level encryption is planned.
- Only the Gemini provider is implemented; the client interface allows adding others.
- `hitl_threshold` exists in the model but is not used yet, because the extraction step returns no confidence score.
- DNS rebinding between the SSRF check and the actual connection is not fully closed; connecting to the pre-validated IP or using an egress proxy is the complete fix.
- Failed LLM extractions cannot be re-run yet, only failed deliveries can be retried.
- Structured JSON logging is not implemented yet.
