# Raksha Bank

A virtual bank with a payment safety assistant and a private Codex demo for the **Paris AI Hackathon — Cybersecurity Edition**, 12 December 2026.

[![Application checks](https://github.com/jkcg-learning/raksha-bank/actions/workflows/app.yml/badge.svg)](https://github.com/jkcg-learning/raksha-bank/actions/workflows/app.yml)
[![Documentation checks](https://github.com/jkcg-learning/raksha-bank/actions/workflows/docs.yml/badge.svg)](https://github.com/jkcg-learning/raksha-bank/actions/workflows/docs.yml)

React, TypeScript, and Tailwind provide the interface; FastAPI enforces identity and permissions; PostgreSQL stores local authentication, encrypted integration tokens, sessions, and confirmation state. The organizers' master bank remains authoritative for balances, payments, profiles, and documents.

**Live:** https://raksha-bank-production.up.railway.app on Railway. Every merge to `main` deploys automatically; see [deployment](docs/DEPLOYMENT.md).

**Current status:** Banking read/write flows have live synthetic-user smoke coverage. Live Mistral verification is blocked by HTTP 402 from the supplied API account. See [verification](docs/VERIFICATION.md) for precise evidence and remaining limits.

The [runtime handoff](docs/HANDOFF.md) is now on `main`. See the [event-day checklist](docs/EVENT_DAY.md), [permissions](docs/PRODUCT.md) and [match playbook](docs/PLAYBOOK.md) for the remaining checks and responsibilities.

## Deployment (Railway)

The infrastructure is defined in [.railway/railway.ts](.railway/railway.ts): a public web service, a private API and PostgreSQL in the EU. Secrets live only in Railway service variables. Merging a green PR into `main` ships it. Read [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) before changing infrastructure, secrets or proxy settings.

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
