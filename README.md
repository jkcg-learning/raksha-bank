# Raksha Bank

A virtual bank with an AI payment-safety assistant for the **Paris AI Hackathon — Cybersecurity Edition**, 12 December 2026.

[![Application checks](https://github.com/jkcg-learning/raksha-bank/actions/workflows/app.yml/badge.svg)](https://github.com/jkcg-learning/raksha-bank/actions/workflows/app.yml)
[![Documentation checks](https://github.com/jkcg-learning/raksha-bank/actions/workflows/docs.yml/badge.svg)](https://github.com/jkcg-learning/raksha-bank/actions/workflows/docs.yml)

React, TypeScript, and Tailwind provide the interface; FastAPI enforces identity and permissions; PostgreSQL stores local authentication, encrypted integration tokens, sessions, and confirmation state. The organizers' master bank remains authoritative for balances, payments, profiles, and documents.

**Deployment:** hosted on Railway; every merge to `main` deploys automatically. See [deployment](docs/DEPLOYMENT.md) for the current address and details.

**Current status (2026-12-12):** live on Railway. All 12 original users are imported, and their encrypted tokens were verified by live logins. Transfers, scheduled payments, and advisor on-behalf payments were tested live and the balances restored. Chat runs through OpenRouter, routed to Mistral. See [verification](docs/VERIFICATION.md) for precise evidence and remaining limits.

The [runtime handoff](docs/HANDOFF.md) is now on `main`. See the [event-day checklist](docs/EVENT_DAY.md), [permissions](docs/PRODUCT.md) and [match playbook](docs/PLAYBOOK.md) for the remaining checks and responsibilities.

## A quick look

<p align="center">
  <img src="docs/screens/landing.png" alt="Raksha Bank landing page" width="100%">
</p>

| Everyday dashboard | Confirm before you send |
| --- | --- |
| ![Dashboard — balance, recent activity and the Ask Raksha assistant](docs/screens/dashboard.png) | ![Transfer review — one final check before the payment is confirmed](docs/screens/transfer.png) |

These are real captures of the running app with fictional demo data; account identifiers (IBANs) are blurred. For the full narrated walkthrough, see the [launch video](marketing/video/README.md).

**Launch video:** a ~65-second narrated launch video lives in [`marketing/video/`](marketing/video/README.md) ([`raksha-demo.mp4`](marketing/video/raksha-demo.mp4)) — real app screenshots, a visible agentic-assistant flow, a custom voice-over, captions and an original soundtrack. No live URL is shown. It is a self-contained package and is not part of the shipping app bundle.

## Deployment (Railway)

The bank is deployed on Railway at the address registered for the game; the live address is not published here. The [team overview](monitor/CLOUD.md#shared-team-overview) has a separate origin and requires a time-limited link.

### Architecture

```mermaid
flowchart LR
  subgraph Internet
    U["Players, attackers,<br/>organizer checks"]
  end
  subgraph Railway["Railway project vigilant-wonder - production - europe-west4 (Amsterdam)"]
    EDGE["Railway edge<br/>HTTPS / TLS"]
    WEB["raksha-bank (web)<br/>nginx + React build<br/>port 8080 - public"]
    API["api<br/>FastAPI / uvicorn + deep-agent chatbot<br/>(LangGraph / deepagents)<br/>api.railway.internal:8000<br/>private only"]
    DB[("Postgres<br/>users, encrypted tokens,<br/>sessions, drafts, rate limits")]
    COL["collector<br/>security telemetry<br/>collector.railway.internal:8443<br/>private TLS"]
    TEAM["team-overview<br/>read-only aggregates"]
  end
  MB["Organizer master bank<br/>bank.kyber.vc"]
  OR["OpenRouter<br/>to Mistral model"]
  GH["GitHub main<br/>+ CI"]

  U -->|HTTPS| EDGE --> WEB
  WEB -->|"/api/*, /healthz<br/>(IPv4, X-Forwarded-For)"| API
  API --> DB
  API -->|"per-user token<br/>(decrypted in memory)"| MB
  API -->|"chat intents only<br/>(no tokens)"| OR
  API -.->|"signals"| COL
  TEAM -->|"read over private HTTPS"| COL
  GH -.->|"merge to main deploys<br/>web + api + collector + team view"| Railway
```

### Services

| Service | Built from | Network | Role |
| --- | --- | --- | --- |
| `raksha-bank` | `frontend/Dockerfile` | **Public**, port 8080 | Serves the React app and proxies `/api/*` to the API. Sets security headers. |
| `api` | `backend/Dockerfile` | Private, `api.railway.internal:8000` | Handles authentication, roles, payments and chat. It is the only holder of user tokens. The pre-deploy step runs the optional user import. |
| `Postgres` | Railway PostgreSQL | Private, no public endpoint | Stores password hashes, Fernet-encrypted master-bank tokens, sessions, payment drafts and rate-limit windows. |
| `collector` | `monitor/Dockerfile` | Private, TLS on `:8443` | Receives authenticated security telemetry. See [monitor/CLOUD.md](monitor/CLOUD.md). |
| `team-overview` | `monitor/Team.Dockerfile` | Separate HTTPS origin, port 8080 | Separate 24-hour links for totals and [sanitized operations](monitor/CLOUD.md#team-operations). |

All services run in `europe-west4-drams3a`. They are defined as code in [.railway/railway.ts](.railway/railway.ts).

### Request path and trust

1. The browser talks HTTPS only to the Railway edge. The edge forwards to nginx in `raksha-bank`.
2. nginx proxies to the API over Railway's private network. It uses IPv4 (`resolver ... ipv6=off`) and appends to `X-Forwarded-For`.
3. The API takes the client IP from 3 entries from the right of `X-Forwarded-For` (`TRUSTED_PROXY_HOPS=3`, verified live). Spoofed entries are ignored.
4. The API decrypts the acting user's token in memory for each master-bank call. Tokens never reach the browser, the model, logs or Git.
5. Chat calls OpenRouter with intent classification only. Server code, not the model, decides rights and payment confirmation.

### Configuration and secrets

| Kind | Where it lives | Examples |
| --- | --- | --- |
| Non-secret settings | `.railway/railway.ts` (reviewed in PRs) | `TRUSTED_PROXY_HOPS`, `ALLOWED_ORIGINS`, `SECURE_COOKIES`, `LLM_PROVIDER=openrouter`, `API_UPSTREAM` |
| Secrets | Railway service variables only, marked `preserve()` in code | `TOKEN_ENCRYPTION_KEY`, `MASTER_SYSTEM_TOKEN`, `OPENROUTER_API_KEY`, `MONITOR_*` |
| Original users | Imported once through a temporary `BOOTSTRAP_JSON` secret, which was then deleted | See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) |

Set or rotate a secret only through stdin, so it never lands in shell history or logs:

```sh
railway variable set OPENROUTER_API_KEY --stdin --service api
```

**Never change `TOKEN_ENCRYPTION_KEY`.** Doing so makes every stored user token unreadable.

### Everyday commands

```sh
# one-time setup on your laptop
brew install railway && railway login
railway link                                  # project vigilant-wonder, environment production
(cd .railway && npm ci --ignore-scripts)      # SDK for the infrastructure file

# status and logs
railway service list                          # check all five services
railway deployment list --service api         # latest deploys and their commit
railway logs --service api                    # API logs (access logs are off by design)
railway logs --service raksha-bank --http     # edge HTTP log: path, status, client IP

# infrastructure changes (in a PR)
railway config plan                           # read-only diff against live
railway config apply                          # asks first; destructive changes need --confirm-destructive

# a merge did not deploy within ~2 min of green CI
railway service source connect --repo jkcg-learning/raksha-bank --branch main --service api
railway service source connect --repo jkcg-learning/raksha-bank --branch main --service raksha-bank
```

### Rules for teammates and coding agents

- **Every merge to `main` deploys to the live bank.** Merge only green PRs. Avoid merging during the defense half unless it is a fix.
- **Change infrastructure in `.railway/railway.ts`** and paste the `railway config plan` output into the PR. Don't click changes into the dashboard, because the next `apply` reverts them.
- **Don't add a public domain or TCP proxy** to `api`, `Postgres` or `collector`.
- **Emergency switches:**
  - `railway variable set CHAT_ENGINE=classifier --service api`: rolls the chatbot back from the deep agent to the one-call router
  - `railway variable set RATE_LIMITS_ENABLED=false --service api`
  - `LLM_PROVIDER=mistral` as the model fallback
- **Roll back** by redeploying the previous successful deployment in the Railway dashboard, or by reverting the commit on `main`. Never delete the Postgres volume.

Full runbook: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). Monitoring: [monitor/CLOUD.md](monitor/CLOUD.md).

## Try the chatbot and dashboard

Run `make codex` on a trusted workstation with the project dependencies and a ChatGPT-signed-in Codex CLI 0.177.3. The [local demo](docs/CHAT_SECURITY.md) runs the actual banking UI, a synthetic ledger and a private operations dashboard. It uses ChatGPT plan usage and never contacts the organizer bank. The normal application supports Mistral. [Basic banking help](docs/CHAT_SECURITY.md#banking-help-without-a-model-key) works without a model key.

## Run locally

Prerequisites: Python 3.12+, Node 24+, Docker Desktop with Compose, and Git. The repository is currently private; an owner must grant teammates access.

1. Clone and prepare the toolchains:

   ```sh
   git clone https://github.com/jkcg-learning/raksha-bank.git
   cd raksha-bank
   make setup
   ```

2. Configure the ignored `.env` and `private/bootstrap.json` privately. See [local configuration](docs/LOCAL.md). Never commit the participant sheet, passwords, user/system tokens, or the Mistral key. Keep the generated encryption key stable. Store participant PDFs under `private/`. Git also ignores numbered copies of the brief downloaded outside this directory.
3. Run `make dev`, then open **http://localhost:8080**. Original users log in with their unchanged sheet credentials; new users sign up through the website.

`make dev` runs web, API, and PostgreSQL as separate local processes in containers. It then imports original identities from the ignored local bootstrap file using read-only master-bank calls. Missing bootstrap credentials leave the database's existing identities unchanged.

For live frontend editing, use the [host development commands](docs/LOCAL.md). The current developer preview uses **http://localhost:5173** with a separate API on port 8000 and PostgreSQL on port 55432.

## Features

- Guest home, signup, username/password login/logout, and autonomous chatbot access.
- Client balances and IBANs, transactions, two-step transfers, weekly/monthly scheduled payments and editing, address/phone changes, and exact text documents.
- Advisor client selection and client operations, with no administration.
- Admin listing/creation, category/limit/status changes and account closure, with no money movement.
- Mistral intent interpretation, authoritative balance lookup, transfer proposals, and invoice parsing. A separate confirmation is required to send a payment; model output never authorizes one.
- CSRF/origin enforcement, opaque sessions, Argon2id password hashes, encrypted tokens, scoped document access, and durable transfer idempotency.
- A private [security operations dashboard](monitor/README.md) with expandable checks, optional local request metrics, sanitized logs and trace timelines. Its scripted demo needs no game credentials.

## Commands

| Command | Purpose |
| --- | --- |
| `make setup` | Create the Python environment, install dependencies, and prepare local config |
| `make codex` | Run trusted local Codex chat and the operations dashboard with simulated funds |
| `make codex-check` | Run the synthetic browser journeys with real Codex calls, consuming ChatGPT plan usage |
| `make dev` | Build/start the local container stack and import supplied identities |
| `make stop` | Stop containers while preserving the database volume |
| `make bootstrap` | Import supplied original identities using read-only calls |
| `make lint` | Python lint/format and frontend lint |
| `make typecheck` | Python and TypeScript checks |
| `make test` | Deterministic API/security and browser-client tests |
| `make build` | Build the frontend for production |
| `make check` | Lint, types, tests, production build, and document/secret checks |
| `cd frontend && node tests/browser-smoke.mjs` | Read-only browser smoke against the local running app |

## Team guide

[Local configuration](docs/LOCAL.md) · [Architecture](docs/ARCHITECTURE.md) · [Verification](docs/VERIFICATION.md) · [Handoff](docs/HANDOFF.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Team](docs/TEAM.md) · [Deployment plan](docs/DEPLOYMENT.md)

[Organizer specification](https://bank.kyber.vc/kit/bank-specification.md) · [Integration guide](https://bank.kyber.vc/kit/README.md) · [API schema](https://bank.kyber.vc/kit/openapi.json)

Licensed under [MIT](LICENSE), attributed to **Raksha Bank team**. No hosting or model credentials are included in Git.
