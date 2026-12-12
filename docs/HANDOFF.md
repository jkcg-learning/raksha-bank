# Team handoff: current application

Start from **`main`**. [PR #11](https://github.com/jkcg-learning/raksha-bank/pull/11) added the working local environment, live API compatibility fixes, tests and containers. [Issue #3](https://github.com/jkcg-learning/raksha-bank/issues/3) remains open for full application acceptance.

## Cloud monitoring

For triage, start with [Request outcomes](../monitor/README.md#reading-request-outcomes). Check coverage, then select an outcome to inspect recent logs and traces. Transfer acknowledgements require a separate authorization check. Reconcile uncertain submissions and balance gaps with the master bank. Chat safeguards may coincide with HTTP failures. No new credentials, bank calls or infrastructure settings are required.

For a quick team check, open the [24-hour team overview](../monitor/CLOUD.md#shared-team-overview). For **Metrics**, **Logs** and **Traces**, use the separate [team operations link](../monitor/CLOUD.md#team-operations). Open a signal, select **See matching logs** and select a request to inspect its timeline. Use **Copy team link** only with approved teammates. Existing overview links retain their original scope.

The [operator handoff](../monitor/CLOUD.md) covers the Local and Cloud views. [Each teammate can run the viewer](../monitor/CLOUD.md#let-teammates-follow-the-hosted-bank) for public checks without bank credentials. The [Railway rollout](../monitor/CLOUD.md#railway-rollout) enables private reporting through an API start override. Verify a fresh collector receipt after deployment. Each laptop needs an authorized private connection, the collector certificate and a read-only token for metrics, logs, traces and protection status. Check coverage before interpreting a zero count.

## Railway chat recovery

The deployed guest endpoint returned HTTP 503 with `chat_unconfigured` on a signup question. [Basic banking help](CHAT_SECURITY.md#banking-help-without-a-model-key) now handles common requests without a model key. The composer remains usable and `GET /api/session` distinguishes `chat_available` from `model_configured`. The [post-deployment check](DEPLOYMENT.md#post-deployment-guest-checks) now requests signup guidance as well as security status. Verify the public web and API together after release.

## Agent protection and recovery

The [provider controls](CHAT_SECURITY.md#provider-controls) cover the planner and classifier. The planner can select reviewed help or request one matching read. Payment and invoice commands stay with the bank. Verify the provider separately from the bank's built-in signup and session security checks. A successful guest check does not establish that inference is working. The background review scan now also retires drafts that have lost local account authority.

## Local chatbot and dashboard integration

The [Codex demo](CHAT_SECURITY.md) runs with `make codex`. It includes a real CLI driver, synthetic bank and private observer. The operator view has 21 signal categories and shows scan freshness, interval, session pauses and stale review closures. Admin chat can prioritize active categories. Session pauses use database-backed counters, independently of model availability. The regular stack still uses Mistral and its billing hold continues. See [verification](VERIFICATION.md) for test scope.

The [post-deployment guest check](DEPLOYMENT.md#post-deployment-guest-checks) needs the approved `RAKSHA_PUBLIC_ORIGIN` repository variable and a successful GitHub production deployment event or a manual run. The local rehearsal used an isolated API. Public verification remains pending.

## Get the latest work

```sh
git clone https://github.com/jkcg-learning/raksha-bank.git
cd raksha-bank
make setup
# Configure .env and private/bootstrap.json privately; see docs/LOCAL.md.
make dev
```

Open **http://localhost:8080**. The default hot-reload port is **5173**. Stop an existing host API before starting a container API on the same port. Prerequisites are Python 3.12+, Node 24+, Docker Desktop with Compose, and repository access. This private repository requires an owner invitation for anyone without access.

## Local checks

After setup, run `make check` at the repository root. The automated tests use synthetic data. They do not require live model or banking calls. See [the guest-only smoke check](LOCAL.md#guest-only-smoke-check) to exercise the proxy without credentials.

## Security review and team coordination

Use the [security guide](SECURITY_PREPARATION.md) for the 20 proposed regression cases and the [browser suite](../e2e/README.md) for the 16 scripted journeys. To investigate a request, expand a signal in the [operator dashboard](../monitor/README.md), select **See matching logs** and open its trace. Keep the operator port private.

Before editing the same module in parallel, agree on who owns each change and check active pull requests and worktrees. Use a separate checkout for concurrent work. Review another contributor’s changes without editing their checkout. In the PR, record the revision tested, evidence, remaining gaps and any handoff to the next owner.

The current deployment plan uses Nginx. Build contexts exclude local agent worktrees, documentation and participant briefs. The [deployment review](DEPLOYMENT.md#proxy-and-release-checks) lists the remaining proxy and rollback checks.

## Implemented and checked on the runtime baseline

- Responsive emerald/navy/ivory landing and account UI, signup/login/logout, transactions, transfer review/confirmation, scheduled payments, profiles, documents, advisor selection, admin management, and chat UI.
- Real FastAPI/master-bank adapter, verified uppercase role/status/category handling, server-side role and account/document/schedule guards, encrypted user tokens, Argon2id passwords, opaque sessions, and CSRF/origin checks.
- Durable, session-bound, expiring payment drafts with stable idempotency; shared UI/chat banking logic; deterministic invoice value extraction; Mistral intent/localization adapter with bounded calls and a EUR 10 allowance.
- Itemized invoices (line items plus `Amount due`/`Please pay`) now pay the agreed total; previously any second EUR amount refused the invoice. Verified on the organizer's sample invoice F-2026-0412 (FR76 7200 6756 0036 0670 3316 732, 18.40 EUR).
- Agentic chatbot: a deepagents planner with helpdesk, banking and invoice subagents on LangGraph (#52). See [ARCHITECTURE.md](ARCHITECTURE.md#agentic-chatbot-52).
- Pass 3 (#59): 300 requests/min per account on signed-in routes, PDF preview 6/min per IP and 3/min per account, and the sweep purges expired sessions and login delays.
- Per-identity rate limits behind real client IPs, and a progressive per-username-and-IP login delay with no lockout (S1, #20; pass 2, #52; see [ARCHITECTURE.md](ARCHITECTURE.md#rate-limits-and-client-identity-s1-20)).
- Separate local web/API/PostgreSQL services, non-root container images, lockfiles, TypeScript/OpenAPI contracts, application CI, and a complete `make check` entrypoint.
- `make check` passed: Python lint/format/types, 40 combined backend/security tests, frontend lint/types, 2 retry/CSRF client tests, frontend production build, documentation links, whitespace, and secret checks.
- Chrome smoke passed for landing, original client login/account, banking tabs, chat panel, logout, and mobile layout. Container builds passed.
- Live dedicated synthetic-user smoke passed signup/login, profile edits, exact text upload/readback, schedule creation/cancellation, transfer review/cancellation, and admin category/limit/status changes. No money-moving confirmation was performed.

## Remaining work to take over

1. **Resolve Mistral billing.** The configured API key returns HTTP 402. The owner is handling this; further live calls are paused. Restart the API after changing `.env`, then verify guest help, exact balance, direct transfers, invoice payment, advisor named-client invoices, cancellation, and multilingual replies. Keep within EUR 10 and a provider-side cap.
2. **Finish organizer acceptance.** All 16 journeys passed in the isolated browser suite. Live acceptance and payment booking remain unverified. Use only dedicated signup users for mutation checks, never original users during play.
3. **Complete admin/advisor and failure QA.** Read-only screens and key guards are checked; final browser-driven admin creation/closure, schedule editing, advisor invoice scenarios, upstream failures, and live-model injection evaluations remain.
4. **Hosting is live on Railway** at https://raksha-bank-production.up.railway.app. Done: system token set, 12 original users imported and verified. Remaining: set a working `MISTRAL_API_KEY`, verify the journeys through the public URL from venue Wi-Fi and mobile data, then register the URL. See [DEPLOYMENT.md](DEPLOYMENT.md).
5. **Keep the issue open until full acceptance.** The initial unfinished baseline was merged explicitly by the owner. Documentation CI alone is not application acceptance, and the local preview is not a public deployment.

Use [VERIFICATION.md](VERIFICATION.md) for evidence and limitations. Follow the [shared engineering instructions](../AGENTS.md) when integrating parallel work.

## Secrets

The supplied team sheet, user/system tokens, passwords, encryption key, and Mistral key are only in ignored local files or encrypted local database fields. They are not included in Git, browser bundles, or container images. A clone will not contain them; obtain them privately from the owner. Keep the encryption key stable or stored user tokens become unreadable. Never paste secrets into source, issues, prompts, or logs.

## Useful commands and sources

`make check` verifies the workspace. `cd frontend && node tests/browser-smoke.mjs` runs read-only local browser smoke with locally supplied credentials. The [local guide](LOCAL.md) covers hot reload, bootstrap, and configuration. The [architecture](ARCHITECTURE.md) explains the trust boundaries.

[Organizer behavior and sixteen checks](https://bank.kyber.vc/kit/bank-specification.md) · [Integration guide](https://bank.kyber.vc/kit/README.md) · [Master-bank schema](https://bank.kyber.vc/kit/openapi.json)

## Local PDF support (#48)

[Invoice preview instructions](LOCAL.md#invoice-pdf-preview-issue-48) cover Documents and chat.
Rebuild the API image for the native dependencies. Check latency and peak memory on
an approved Railway environment with synthetic invoices before release. Local tests
cover a digital invoice and an image-only scan. The two small fixtures under
`backend/tests/fixtures` are generated PDFs with synthetic banking details.
