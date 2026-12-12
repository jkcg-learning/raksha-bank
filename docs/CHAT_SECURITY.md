# Chat and automatic protection

## Banking help without a model key

The public site keeps chat available when the selected provider has no key. The session flag `chat_available` covers the whole assistant. `model_configured` reports a configured model driver or credential and cannot verify billing or uptime. **Basic banking help** uses the bank's own replies and a limited set of request patterns. It never uses the operator's Codex login.

Public FAQs such as “How do I open an account?” use reviewed text before model routing. With no key or no remaining budget, the same handler recognizes common English, French and Chinese questions. It supports balance checks and a narrow set of explicit invoice and transfer requests, including “Check my latest invoice”, “Pay the invoice I just uploaded” and “Send EUR 10 to” followed by an IBAN. Advisors still select a client and any named client must match. These requests pass through the normal permission, risk, draft and confirmation checks. Questions and ambiguous instructions cannot authorize a transfer.

Balance requests always use this bank-code path, even with the agent engine and a working model, because organizer check 6 must not depend on planner tool choices. A planner run refused by the tool policy (`chat_format`) falls back to text-only rules and never to a payment.

A provider connection failure can still return basic read-only help. It cannot turn that failed request into a payment draft. Invalid model output is rejected. Unrecognized wording can require a rephrase, and some warnings remain in English. A passing basic chat check leaves live model quality, availability and billing unverified. See the [no-model browser checks](../e2e/README.md#run-locally).

## Provider controls

The hosted API uses OpenRouter with Mistral routing. Both chat engines reserve every attempted call in the same database transaction as their daily limits. Neither engine automatically retries a provider failure or changes providers. The limits below are bank defaults. Apply changes to all API workers at startup.

| Setting | Default | Effect |
| --- | --- | --- |
| `CHAT_DAILY_CALLS` | 40 | Counts model calls per authenticated user across sessions or per guest session, reset at UTC midnight. A single planner turn can use several calls. |
| `CHAT_GUEST_POOL_CALLS` | 200 | Limits aggregate daily guest calls, including new sessions. |
| `CHAT_KILL_SWITCH` | false | Set to true to pause external model calls. The bank continues handling reviewed help, explicit commands and confirmations. |
| `CHAT_BREAKER_EPOCH` | 0 | Increment after resolving a provider hold to resume the same credential. Switching credentials also isolates the previous hold. |

The provider pause is shared through the database. HTTP 401, 403 or 429 starts a ten-minute pause. HTTP 402 holds calls until an operator resolves billing and resets the pause. A later short pause cannot shorten a billing hold. Check provider status and budget privately. Keep the provider-side spending cap because the EUR 10 application meter is an estimate. A reset does not clear quotas or the meter.

Each API process allows eight simultaneous model turns. Requests exceeding capacity receive a temporary busy response. A failed turn cannot become a payment. Confirmations, built-in help and the protection loop run without the provider. The dashboard records categorical model errors and containment signals. A provider failure never counts as a customer violation.

## Run the private demo

Use a trusted single-user workstation with Python 3.12+, Node 24, the project dependencies and Codex CLI 0.177.3. Use the normal [ChatGPT sign-in](https://learn.chatgpt.com/docs/auth) with an eligible plan. The runner verifies the CLI version and login method. It never imports authentication files, signs in for you or falls back to Mistral. Codex requires a network connection and consumes plan usage. The demo has no OpenAI API key requirement.

```sh
# From the repository root, if dependencies are missing
python3 -m venv .venv
.venv/bin/python -m pip install -e './backend[dev]'
npm --prefix frontend ci

# Only if Codex is signed out
codex login

make codex
```

Choose a fresh, disposable password at the hidden terminal prompt to enable the seeded demo logins `client`, `advisor` and `admin`. Press Enter to skip those logins. The terminal prints the random loopback address of the bank and the [private dashboard](http://127.0.0.1:8765). Keep both ports private. Do not tunnel them or share a personal Codex login. Ctrl+C stops both processes. Normal shutdown removes the temporary SQLite database and summary under the ignored `.raksha-demo/` directory.

Use fictional information only. The client starts with simulated funds and a sample bill. Try **Check my latest invoice** to inspect the document without preparing a payment. Then ask to pay it and choose **Cancel**. Try **Check my session security** to see scan freshness and any payment pause without a model call. In the admin account, **Review security activity** summarizes recent dashboard findings. The demo ledger supports the browser test journeys and read-only admin observations. It does not implement full bank administration.

The normal `make dev` stack uses PostgreSQL, the organizer bank and the configured model provider. Only the explicit local demo injects Codex into the bank's chat handler. OpenAI's [non-interactive CLI guidance](https://learn.chatgpt.com/docs/non-interactive-mode) describes ephemeral sessions and structured output. The CLI runs on the host. A trusted local CLI and operating system remain required. Do not expose this setup to untrusted users or a public bank.

## What the server does

- In the private demo a short-lived CLI process receives a masked message and a server-supplied role. It can select a predefined topic, action, language and verbatim advisor target. The server verifies the target. Recognized credentials are refused or masked. Recognized IBANs, amounts and contact patterns are masked. Other free text, including names a person types, can reach the provider. Never enter private data.
- The model sees no bank document, token, payment draft, balance, transaction history or authorization context beyond the role. The API reads the authorized document and extracts one unambiguous EUR amount and beneficiary. On an itemized invoice, the lines that state the total or ask for payment (for example `Amount due`, `Please pay`, `Total`, `Montant à payer`) decide the amount, but only if they all agree on one well-formed value; otherwise nothing is prepared. Direct transfers require one explicit amount and IBAN. The review includes document metadata from the bank. Confirming or declining requires a subsequent user action tied to that session, channel and selected client. With the default `CHAT_REQUIRE_SELECTION=true`, advisors must first select the client. With `CHAT_CONFIRM_STRICT=true`, bare assent such as “yes” keeps the review open without sending money. Use **Confirm** or **Cancel**. Both settings apply at API startup.
- Risk warnings cover pressure or changes in payment instructions, amounts at or above half the available balance, and a matching locally completed payment in approximately the past day. Matching uses the stored review expiry as a time estimate. External payments can be missed. These checks do not verify a supplier's identity or detect all fraud.
- Payment outcomes are selected from fixed server wording. English receipts are also localized for French, Spanish, Portuguese, German, Italian and Chinese. Other receipts fall back to English. General answers and review explanations use reviewed bank text with an English fallback. The API never asks the model to translate a review. Detection phrases and translations can be wrong.

## Protection loop

Request checks run while the API is up, including when chat is unavailable. The API rejects invalid requests immediately. Five qualifying violations in a 60-second window close pending reviews and pause new payment operations in **that authenticated browser session** for five minutes. Qualifying events include explicit attempts to override controls, rejected review context and permission or record-ownership denials on origin- and CSRF-validated writes. The pause covers transfer preparation, confirmation and schedule writes. It never suspends a user, reverses a transaction or modifies the master bank. Read access, logout and normal work in other sessions remain available. A new login starts a separate session.

Both the dashboard and the protection loop consume the same five-minute observation window. Every five seconds the observer supplies aggregate detections directly in memory. An active critical category changes the review scan interval from ten seconds to two after the current wait. The scan closes only pending drafts that have expired, lost their matching session, been superseded or lost local actor or client authorization. Completed payments and uncertain outcomes stay intact. If the feed is over 20 seconds old, accelerated scanning reverts to the regular schedule. A scan older than 30 seconds is shown as unverified. Aggregate observations never cause a session pause.

The observer is included in `make codex`. For the organizer stack, use the [single-worker observer setup](../monitor/README.md#enable-local-security-signals-and-observability). The plain API still enforces request checks and scans reviews without a dashboard. `SECURITY_SESSION_PAUSES=false` disables **new** pauses. `SECURITY_ADAPTIVE_SCAN=false` retains the normal ten-second cadence. Restart the API to apply changes. The isolated demo ignores the developer's dotenv and uses defaults.

The private dashboard exposes recent signals and redacted traces. The bank's `GET /api/admin/security` is admin-only and shows startup counters plus the latest twelve event labels and timestamps. Session holds are database-backed. Activity summaries reset on worker restart. The operator can inspect activity privately without sending customer records to a model. On an admin's explicit request in the local demo, Codex may rank only allowlisted category names and counts in the highest active severity. The API chooses predefined follow-up guidance and discards unrecognized selections. No model is polled in the background.

## OWASP review

This design uses the [OWASP Top 10 for Agentic Applications 2026](https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/) as a review guide. The table describes local controls and residual limits. It does not certify compliance.

| Risk | Control and remaining exposure |
| --- | --- |
| ASI01 | Separate text classification from authority. Invoice prose stays outside prompts. Heuristics can miss novel wording. |
| ASI02 | Filter advertised tools and validate calls again at dispatch. Block payment, file and shell tools. Reject tool activity in the demo CLI stream. |
| ASI03 | Validate current identity, role, account ownership, document membership, selected client and approval context on the server. |
| ASI04 | Pin the runtime libraries and check the demo CLI version. Disable demo plugins, apps and user config. Local binary provenance still depends on the operator. |
| ASI05 | Pass input on stdin with a fixed argument list, read-only sandbox and shell tools disabled. The host process is not a hardened public inference service. |
| ASI06 | Start fresh CLI turns. Bank sessions retain the reply language and a separate draft pointer. The browser keeps chat text in memory. |
| ASI07 | Allow one planner delegation and one specialist tool call. Use bank-rendered results. Disable delegation in the CLI demo. Never accept instructions from exported telemetry. |
| ASI08 | Bound concurrent runs, steps and spend. Pause on billing or authorization errors. Never retry uncertain payments automatically. |
| ASI09 | Show source, paying client, amount, IBAN and warnings. Separate inspection, preparation and approval. A human must still verify the beneficiary. |
| ASI10 | Reject unexpected activity, restrict session effects, expose scan freshness and allow the operator to stop the runner. No host-wide detection or tamper-proof audit store is provided. |

See the [OWASP logging guidance](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) for the distinction between security event monitoring and a durable audit trail. The application does not monitor host files, external traffic or other banks. No external incident notifications are sent.
