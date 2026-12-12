# Architecture

Owner-approved: React/TypeScript/Tailwind web app, FastAPI/Python API, PostgreSQL, Mistral API, one repository with separate frontend/API deployables. MIT attribution is Raksha Bank team. The production stack runs on Railway.

```mermaid
flowchart LR
    Browser[Browser] --> Web[React UI / same-origin web proxy]
    Web --> API[FastAPI authorization boundary]
    API --> DB[(PostgreSQL: local auth, encrypted tokens, sessions, drafts)]
    API --> Master[Organizer master bank]
    API --> Mistral[Mistral: intent and language]
```

## Rate limits and client identity (S1, #20)

Limits are stored in PostgreSQL `rate_windows` under HMAC keys. No raw IP or username is stored.

| Bucket | Limit |
| --- | --- |
| Login per IP | 60 per minute |
| Login per username and client IP | 5 free failures per 15 minutes, then a `Retry-After` of 2^(n-5) seconds, capped at 60 seconds. There is no lockout, and a success resets the counter for that address. The counter includes the client IP, so failures from one address never delay the real user, the advisor or the organizer checker on another address. |
| Signup | 5 per hour per IP, 2 per hour per session, 30 per hour globally. The global bucket counts only requests that pass local username and IBAN validation, so rejected attempts from many addresses cannot block the organizer signup check. |
| Chat | 60 per minute per IP; 30 per minute per signed-in user; 20 per minute per guest session |

A 429 response carries `Retry-After`. The client IP is the `X-Forwarded-For` entry `TRUSTED_PROXY_HOPS` places from the right. Entries further left are client-supplied and ignored. Set the value to the exact number of proxies that append to the header: 1 for local nginx, 3 on Railway (verified; see [DEPLOYMENT.md](DEPLOYMENT.md)). If the API port is ever exposed, set it to 0. `RATE_LIMITS_ENABLED=false` is the emergency off switch; runtime per-bucket flags arrive with S3 (#22).

## Trust and data boundaries

- The browser sends an opaque HttpOnly cookie and a CSRF header. The API checks allowed origins on writes, validates the session, and rechecks the live actor's role/status.
- Original `STANDARD`/`PREMIUM` master roles map to the application's `client`; `ADVISOR` and `ADMIN` map separately. Organizer enums are normalized at the adapter boundary.
- A client targets only their own local identity. An advisor targets a client; an admin accesses user administration only. ID-bearing document and schedule routes check membership before reading or mutating the organizer record. The admin update route accepts only a plain user ID (letters, digits, `_`, `.`, `-`, starting with a letter or digit), so it cannot rewrite the upstream path or query.
- Master-bank system/user tokens are never browser or model inputs. User tokens are Fernet-encrypted at rest; passwords are Argon2id hashes. The encryption key and system/model keys are runtime secrets.
- The master bank remains authoritative for money and bank-owned records. The API uses integer cents and mod-97 IBAN validation. Signup forwards the reference IBAN exactly as typed after validation.
- UI transfer preparation persists exact sender, target, recipient, amount, creator session, expiry, and an idempotency key. A distinct confirmation revalidates rights and locks the draft. Replays return the stored result. The draft ID stays fixed as the upstream idempotency key. A transfer with an unknown bank outcome requires reconciliation. Confirming or cancelling the same unresolved draft cannot send another write. The browser reuses a pending request key after network interruption.
- The configured classifier chooses from a bounded intent schema. It cannot execute a transfer. Invoice values come from server-side text extraction; ambiguous payment values fail safely. Document prose never becomes an instruction or a system prompt. Separate-message confirmations are processed by server code. The session retains only the last reply language for follow-up messages.
- Model output does not provide authoritative banking facts or success assertions. General answers come from canonical public facts; balances and payment summaries come from actual API data. Localization receives static prose without tokens or account data.

## Chat runtime and protection

The standard API supports Mistral and [basic banking help](CHAT_SECURITY.md#banking-help-without-a-model-key). The session reports overall chat availability separately from whether a model is configured. The basic route uses the same validated intent schema, server-controlled account access and review lifecycle. The [trusted local demo](CHAT_SECURITY.md) injects a schema-constrained Codex CLI driver into the same handler with a synthetic ledger. It starts the existing private observer and dashboard. The dashboard and API protection loop use the same in-process signal counts. Report files are display-only. The API checks every payment against session containment and periodically closes stale pending drafts. Neither prompts nor dashboard inputs authorize a transfer.

`GET /api/session` reports demo mode, chat configuration and any hold expiry. `POST /api/chat` returns allowlisted text, warning and source fields, and a typed review only for a prepared transfer. `GET /api/admin/security` returns redacted operational counts and recent labels after an admin check. The HTTP contracts define exact shapes.

## Modules and contracts

`frontend/` consumes HTTP/JSON and browser-safe types in `contracts/api.ts`. It never imports Python or accesses database tables. `backend/raksha/` separates config, persistence, authentication, master-bank transport, banking invariants, chat, input schemas, and routes. Both UI and chatbot payment paths call `Banking`.

`contracts/openapi.json` is generated from the application API, not the organizer schema. Changes to endpoints should update it and the corresponding browser types.

## Operations and costs

The optional [private telemetry channel](../monitor/CLOUD.md) runs outside the banking HTTP contract. Observed API workers publish allowlisted snapshots with a write-only credential. A separate collector pools bounded windows for the read-only laptop agent. Only the local dashboard serves the operator UI. No snapshot feeds back into the API protection loop. The original loopback observer remains available without the collector.

Local web/API/database are separate processes. API access logs are disabled to avoid accidental sensitive URL capture; error envelopes contain safe codes/messages and request references, not upstream bodies or credentials. This is a hackathon baseline, not a fully instrumented production platform; formal audit trails, external alerts, reset cleanup automation, and backup/recovery drills remain follow-up work.

The local model meter atomically reserves EUR 0.005 per attempted call against the accepted EUR 10 allowance. It is conservative application accounting, not an actual provider bill. Keep a provider-side spending cap. Hosting has no approved monthly floor yet; containers and PostgreSQL deployment requirements are described in [DEPLOYMENT.md](DEPLOYMENT.md). No cloud resources have been provisioned.

## Agentic chatbot (#52)

The chatbot is a **deep agent**: deepagents running on LangGraph, routed through OpenRouter to Mistral. It runs inside the `api` service on Railway. `backend/raksha/agent.py` holds it, and `chat.py` calls it.

```mermaid
flowchart TD
  M[User message] --> F{"Deterministic front<br/>Confirm/Cancel, safety screen, FAQ"}
  F -->|handled| R[Reply]
  F -->|otherwise| P["Planner (deep agent)"]
  P -->|task| H["helpdesk subagent<br/>bank_help"]
  P -->|task| B["banking subagent<br/>get_balance, recent_transactions,<br/>scheduled_payments, request_transfer"]
  P -->|task| I["invoices subagent<br/>check_latest_invoice, request_invoice_payment"]
  H --> P
  B --> P
  I --> P
  P -->|"read-only answer<br/>(output filter)"| R
  P -->|"payment requested"| S["Server code: parse IBAN/amount from the user's own text or invoice,<br/>risk checks, immutable session-bound draft"]
  S --> C[Review card; the user must reply Confirm]
```

Explicit payment and invoice commands, such as "send 12.50 EUR to <IBAN>" or "pay my latest invoice", are routed deterministically by `basic_chat.offline_intent` straight to the server's draft path. A model can't drop or reinterpret them. Live testing showed the model sometimes answered with the balance instead of requesting the transfer. The agent handles reads, help and everything else, and replies in plain text with Markdown stripped.

Guarantees, enforced in code and covered by `backend/tests/test_agent.py`:

- **Identity:** taken from the server session. No tool accepts a user id, role or token. Guests receive only `bank_help`. An advisor must select a client in the UI.
- **Data minimization:**
  - Read tools return allowlisted numbers only: amount, date, direction, status.
  - Free text that attackers control never reaches the model: transfer references, counterparty IBANs, invoice prose and document labels.
- **Payment authority:**
  - `request_transfer` and `request_invoice_payment` take no payee or amount. Server code extracts them from the user's message or invoice. The draft is session-bound and expiring, and money moves only on a separate Confirm.
  - Model text claiming money was sent is replaced.
- **Sandbox:** there is no code execution. The deepagents default state backend has no shell, and its virtual files live only in one request's state. No checkpointer is used, so no transcript is persisted.
- **Bounds:**
  - at most 8 model calls, 25 seconds and 24 graph steps per turn
  - every model call reserves budget in the PostgreSQL meter
  - a provider failure falls back to the offline deterministic answers and never to a payment
- **Output filter:** replies containing credentials, links or markup, or longer than 1200 characters, are replaced with reviewed copy.

Rollback: `railway variable set CHAT_ENGINE=classifier --service api` restores the earlier one-call classifier. The deterministic front and the payment path are shared, so behavior stays the same apart from the router.
