# Verification record

Recorded 12 December 2026. A passing build is not a complete organizer acceptance pass.

## Payment review branch

- After integrating the runtime changes from PR #11, `make check` passed with 66 backend tests and 12 frontend tests. The checks included lint, formatting, types, a production web build, documentation and secret scanning.
- All 16 synthetic Chromium journeys passed against that build using the separate QA runner at `dd9f3e5`. It used a local ledger, SQLite and scripted model replies. The runner is maintained separately from this branch.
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
