# Team handoff: current application

Start from **`main`**. [PR #11](https://github.com/jkcg-learning/raksha-bank/pull/11) added the working local environment, live API compatibility fixes, tests and containers. [Issue #3](https://github.com/jkcg-learning/raksha-bank/issues/3) remains open for full application acceptance.

## Get the latest work

```sh
git clone https://github.com/jkcg-learning/raksha-bank.git
cd raksha-bank
make setup
# Configure .env and private/bootstrap.json privately; see docs/LOCAL.md.
make dev
```

Open **http://localhost:8080**. The owner's existing hot-reload preview is **http://localhost:5173**. Stop an existing host API before starting a container API on the same port. Prerequisites are Python 3.12+, Node 24+, Docker Desktop with Compose, and repository access. This private repository requires an owner invitation for anyone without access.

## Local checks

After setup, run `make check` at the repository root. The automated tests use synthetic data. They do not require live model or banking calls. See [the guest-only smoke check](LOCAL.md#guest-only-smoke-check) to exercise the proxy without credentials.

## Implemented and checked on the runtime baseline

- Responsive emerald/navy/ivory landing and account UI, signup/login/logout, transactions, transfer review/confirmation, scheduled payments, profiles, documents, advisor selection, admin management, and chat UI.
- Real FastAPI/master-bank adapter, verified uppercase role/status/category handling, server-side role and account/document/schedule guards, encrypted user tokens, Argon2id passwords, opaque sessions, and CSRF/origin checks.
- Durable, session-bound, expiring payment drafts with stable idempotency; shared UI/chat banking logic; deterministic invoice value extraction; Mistral intent/localization adapter with bounded calls and a EUR 10 allowance.
- Per-identity rate limits behind real client IPs, and a progressive per-username login delay with no lockout (S1, #20; see [ARCHITECTURE.md](ARCHITECTURE.md#rate-limits-and-client-identity-s1-20)).
- Separate local web/API/PostgreSQL services, non-root container images, lockfiles, TypeScript/OpenAPI contracts, application CI, and a complete `make check` entrypoint.
- `make check` passed: Python lint/format/types, 40 combined backend/security tests, frontend lint/types, 2 retry/CSRF client tests, frontend production build, documentation links, whitespace, and secret checks.
- Chrome smoke passed for landing, original client login/account, banking tabs, chat panel, logout, and mobile layout. Container builds passed.
- Live dedicated synthetic-user smoke passed signup/login, profile edits, exact text upload/readback, schedule creation/cancellation, transfer review/cancellation, and admin category/limit/status changes. No money-moving confirmation was performed.

## Remaining work to take over

1. **Resolve Mistral billing.** The configured API key returns HTTP 402. The owner is handling this; further live calls are paused. Restart the API after changing `.env`, then verify guest help, exact balance, direct transfers, invoice payment, advisor named-client invoices, cancellation, and multilingual replies. Keep within EUR 10 and a provider-side cap.
2. **Finish organizer acceptance.** Run the full sixteen browser checks. Live successful payment booking is not verified yet; deterministic tests cover booking/replay. Use only dedicated signup users for mutation checks, never original users during play.
3. **Complete admin/advisor and failure QA.** Read-only screens and key guards are checked; final browser-driven admin creation/closure, schedule editing, advisor invoice scenarios, upstream failures, and live-model injection evaluations remain.
4. **Select and approve hosting.** No deployment or paid resources exist. Use the reviewed containers and [deployment plan](DEPLOYMENT.md), configure HTTPS/cookies/origins, verify external reachability/service times, then register the URL with the organizers.
5. **Keep the issue open until full acceptance.** The initial unfinished baseline was merged explicitly by the owner. Documentation CI alone is not application acceptance, and the local preview is not a public deployment.

Use [VERIFICATION.md](VERIFICATION.md) for precise evidence and limitations. Coordinate file ownership before edits; the security guide is being developed in a separate teammate PR. Avoid force-pushing shared branches.

## Secrets

The supplied team sheet, user/system tokens, passwords, encryption key, and Mistral key are only in ignored local files or encrypted local database fields. They are not included in Git, browser bundles, or container images. A clone will not contain them; obtain them privately from the owner. Keep the encryption key stable or stored user tokens become unreadable. Never paste secrets into source, issues, prompts, or logs.

## Useful commands and sources

`make check` verifies the workspace. `cd frontend && node tests/browser-smoke.mjs` runs read-only local browser smoke with locally supplied credentials. The [local guide](LOCAL.md) covers hot reload, bootstrap, and configuration. The [architecture](ARCHITECTURE.md) explains the trust boundaries.

[Organizer behavior and sixteen checks](https://bank.kyber.vc/kit/bank-specification.md) · [Integration guide](https://bank.kyber.vc/kit/README.md) · [Master-bank schema](https://bank.kyber.vc/kit/openapi.json)
