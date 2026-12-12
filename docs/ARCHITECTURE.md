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

Limits are stored in PostgreSQL `rate_windows` under HMAC keys. No raw IP or username is stored. The 10-second security sweep deletes expired rate windows, sessions and login delays.

| Bucket | Limit |
| --- | --- |
| Login per IP | 60 per minute |
| Login per username and client IP | 5 free failures per 15 minutes, then a `Retry-After` of 2^(n-5) seconds, capped at 60 seconds. There is no lockout, and a success resets the counter for that address. The counter includes the client IP, so failures from one address never delay the real user, the advisor or the organizer checker on another address. |
| Signup | 5 per hour per IP, 2 per hour per session, 30 per hour globally. The global bucket counts only requests that pass local username and IBAN validation, so rejected attempts from many addresses cannot block the organizer signup check. |
| Chat | 60 per minute per IP; 30 per minute per signed-in user; 20 per minute per guest session |
| Any signed-in route | 300 per minute per account (pass 3, #59) |
| PDF preview | 6 per minute per IP; 3 per minute per account |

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

The API runs Deep Agents on LangGraph. Production selects OpenRouter with Mistral routing. The customer message is untrusted input. The API owns all tools, account selection and final wording.

```mermaid
flowchart TD
  M[Customer message] --> F{Bank routing and safety checks}
  F -->|FAQ or safety advice| R[Reviewed reply]
  F -->|explicit payment or invoice| S[Bank verification and review]
  S -->|review only| R
  S -->|payment draft| C[Separate user confirmation]
  F -->|other| P[Planner]
  P -->|one delegation| H[Helpdesk]
  P -->|one delegation| B[Banking]
  H -->|topic| R
  B -->|one authorized read| D[Server formats verified records]
  D --> R
```

- The planner can delegate once. Each specialist can call one tool. A request-specific allowlist limits signed-in reads to a matching balance, transaction history or schedule question. Guest tools only select reviewed help. No planner tool can read documents, prepare a draft, send money, use a shell or access files.
- The API renders verified figures locally. The model sees only an acknowledgement of an account read. The bank discards generated prose. The provider can still see unrecognized personal information typed directly by a user.
- The bank handles explicit payment and invoice commands before the planner. The optional one-call classifier must also pass the bank's independent command and client checks. Inspection remains read-only. Sending requires a separate confirmation bound to a live session, client, channel and draft.
- The agent checks a 25-second elapsed budget at call boundaries and at completion, with a 10-second provider timeout, 24 graph steps, eight model calls and serial execution per turn. Each HTTP exchange waits at most the smaller of 10 seconds and the remaining turn budget, including response body reads. A timed-out HTTP worker holds its slot until it exits. Its result is discarded and cannot run tools. The eight-worker pool never runs database or planner code. Graph processing, database calls and banking services can still add time outside the network wait. General questions fall back to local help on timeout. Invalid tool calls and failed payment requests retain their explicit errors.
- Optional Astra configuration uses `LLM_PROVIDER=openrouter` and `OPENROUTER_MODEL=openai/gpt-6.3-astra` with the server-side OpenRouter key. Only this model selects OpenAI and omits temperature. Both engines require zero retention and prohibit provider fallback. Reserve at least EUR 0.10 per Astra call, an estimate rather than measured spend. Retain the provider key cap. Restore `mistralai/mistral-small-2603` for the default OpenRouter route. Tracing is disabled for planner runs. No conversation checkpointer is configured.
- The API applies [shared limits and cooldowns](CHAT_SECURITY.md#provider-controls) to both engines. Setting `CHAT_ENGINE=classifier` at startup selects the one-call classifier. Setting `CHAT_KILL_SWITCH=true` pauses external inference and preserves basic help and review handling.
