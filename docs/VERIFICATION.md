# Verification record

Recorded 12 December 2026. A passing build is not a complete organizer acceptance pass.

## Chat defense checks

Run `make check` with the PDF and OCR dependencies installed. The agent suite runs the planner and specialists against scripted messages and a synthetic OpenRouter transport using the real SDK. It checks the advertised tools, read privacy, false balance claims, duplicate calls, billing holds and the operator pause. Classifier tests cover malformed replies, shared quotas and cooldowns. Basic banking tests cover ambiguous confirmation, unauthorized invoice requests and revocation of pending reviews. These checks use a synthetic ledger and SQLite. They do not measure production concurrency or consume paid model calls.

## Cloud monitoring regression checks

The monitor browser check exercises local and cloud switching, two reporting workers, loss of telemetry and the public-only view. The isolated HTTPS test uses synthetic workers. Live private telemetry still needs the [deployment handoff](../monitor/CLOUD.md#activation-handoff).

The guest chat limit test holds the application clock inside one fixed minute for 21 requests and checks a second visitor. It advances across the minute boundary to verify that the original visitor can chat again. This avoids an intermittent assertion when CI naturally crosses that boundary. The deployed limiter is unchanged.

## Local Codex and security dashboard

On local `main` at `4b98efe` with the chatbot changes, `make check` passed 118 backend and 12 frontend tests. All 16 browser journeys passed with scripted replies and again with the signed-in Codex CLI 0.177.3. The final Codex run used English synthetic prompts, including supplier safety, read-only invoice inspection, a separate confirmation and advisor cancellation. The bank was an in-memory synthetic ledger with SQLite application state. No organizer transfer or Mistral call ran.

The monitor suite passed 48 tests. Its browser check covered four scripted guest cases, the alert, log and trace views, refresh and mobile widths. A separate browser run verified recurring scan timestamps, redaction of synthetic input, a session pause, admin access and the Codex triage path. A mobile check at 390 × 844 verified warning placement, cancellation and absence of horizontal overflow. The local host and forwarded-header guards were checked.

Coverage excludes live provider multilingual accuracy, real-bank booking, PostgreSQL races, multi-worker aggregation, host intrusion detection and production load. See [chat security](CHAT_SECURITY.md) for scope and residual risks.

The [post-deployment guest checks](DEPLOYMENT.md#post-deployment-guest-checks) passed an in-process rehearsal using the real API, a synthetic homepage and SQLite. The tests also rejected an insecure session cookie and demo responses. A deployed URL and GitHub workflow run are still pending.

## Payment review branch

- After integrating the runtime changes from PR #11, `make check` passed with 66 backend tests and 12 frontend tests. The checks included lint, formatting, types, a production web build, documentation and secret scanning.
- All 16 synthetic Chromium journeys passed against that build using the [QA runner](../e2e/README.md) from PR #13. It uses a local ledger, SQLite and scripted model replies.
- The new tests cover mismatched receipts, unknown bank outcomes, blocked replay and cancellation, and retaining the review when translation fails. Live payment confirmation, PostgreSQL concurrency and real model behavior still need verification.

## Previously verified on the runtime baseline

- Python lint/format and static typing.
- Forty combined deterministic API/security tests: role boundaries, fresh identity checks, cross-account denial, document ownership, CSRF/origin denial, wrong password handling, exact cents/mod-97, encrypted signup token storage, unchanged reference IBAN forwarding, invoice parsing, separate confirmation, expiry, replacement/cancellation, advisor invoice cancellation, and idempotent replay.
- Two frontend-client tests for CSRF/exact inputs and retry-key reuse after a network interruption.
- Frontend TypeScript, lint, and production build; API/web container builds.
- Local Chrome smoke: public landing, original client login, live account, transaction/document/profile/scheduled tabs, chat panel, logout, and mobile overflow check.
- Read-only live master-bank validation for all twelve original identities; client accounts/profiles and admin response schemas.
- Live dedicated synthetic-user smoke: signup/login with zero opening balance, profile phone/address update, document upload and exact readback, monthly schedule creation and cancellation, and transfer review/cancellation. Admin category, limit, and status changes were also verified on that synthetic user. No money-moving confirmation ran.

## Blocked or not yet verified

- Actual Mistral replies: the supplied key returns HTTP 402. No further model calls while the owner resolves billing.
- Full browser-driven signup, scheduled editing, admin mutation, and advisor invoice workflows need their final acceptance run.
- No live successful transfer has been sent by this agent. Confirmation booking/replay is covered by deterministic tests; original game accounts were not used for mutation tests.
- The full sixteen-check organizer sequence, multilingual provider behavior, prompt-injection evaluations against the live model, external HTTPS reachability, and sustained service levels remain pending.
- No cloud deployment, game URL registration, or production release has happened.

Use only synthetic signup users for mutation checks. The organizers prohibit self-testing transfers from original users during play. Never claim these remaining checks passed from a screen's presence or from documentation-only CI.
