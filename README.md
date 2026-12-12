# Raksha Bank

An online virtual bank with an AI chatbot, planned for the **Paris AI Hackathon — Cybersecurity Edition**, 12 December 2026.

[![Documentation checks](https://github.com/jkcg-learning/raksha-bank/actions/workflows/docs.yml/badge.svg)](https://github.com/jkcg-learning/raksha-bank/actions/workflows/docs.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**Status — application work in progress.** The React frontend and FastAPI backend are on `main`. Local tests use synthetic data. Live integration, service-level compliance and deployment remain unverified.

## Start here

1. Read the [application handoff](docs/HANDOFF.md) for verified local setup, tests and remaining integration work.
2. Check the [permission matrix](docs/PRODUCT.md) and [event-day checklist](docs/EVENT_DAY.md) before changing banking behavior.
3. Start a branch from current `main` and follow [CONTRIBUTING.md](CONTRIBUTING.md).

Keep the participant PDF and restricted notes in the ignored `private/` directory. Leave them out of links, issues and pull requests. The ignore rule also covers numbered downloads of the participant brief.

## What is in this repository

- `frontend/` contains the React, TypeScript and Tailwind interface for guest chat, authentication, client banking and advisor and admin workspaces.
- `backend/` contains the FastAPI application, SQLAlchemy storage, master-bank adapter, server-side authorization and Mistral integration. PostgreSQL is the intended database. Local tests use SQLite.
- `contracts/` contains browser-facing types. Master-bank tokens belong on the server.

The organizers' master bank holds the funds and records operations. When a transfer outcome is uncertain, check those records before attempting a new payment. A local review alone cannot establish that funds moved.

| Document | Purpose |
| --- | --- |
| [Hackathon brief summary](docs/HACKATHON.md) | Confirmed facts, schedule, and game boundaries |
| [Product and MVP plan](docs/PRODUCT.md) | Permission matrix, proposed acceptance checks and unknowns |
| [Event-day checklist](docs/EVENT_DAY.md) | Account readiness, build milestones and registration by 13:30 Paris time |
| [Match playbook](docs/PLAYBOOK.md) | Red and Blue pool schedules, score checks, incident response and handoffs |
| [Team](docs/TEAM.md) | Proposed responsibilities, backups and how to join |
| [Contributing](CONTRIBUTING.md) | Issues, branches, pull requests, and checks |
| [Security](SECURITY.md) | Private reporting and token-handling expectations |
| [Agent instructions](AGENTS.md) | Repository rules and owner approval requirements |

Released under the [MIT license](LICENSE), with initial attribution to **Raksha Bank team**.
