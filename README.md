# Raksha Bank

An online virtual bank with an AI chatbot, planned for the **Paris AI Hackathon — Cybersecurity Edition**, 12 December 2026.

[![Documentation checks](https://github.com/jkcg-learning/raksha-bank/actions/workflows/docs.yml/badge.svg)](https://github.com/jkcg-learning/raksha-bank/actions/workflows/docs.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**Status: repository preparation only.** There is no banking application, chatbot, or deployed service yet. Implementation starts on site after the organizers supply the full bank specification. This repository is ready for participants to read, plan, and contribute to.

## Start here

1. Clone the repository: `git clone https://github.com/jkcg-learning/raksha-bank.git`, then `cd raksha-bank`.
2. Read the [brief summary](docs/HACKATHON.md) and [MVP plan](docs/PRODUCT.md). Start the [event-day checklist](docs/EVENT_DAY.md) with the account checks before the build window.
3. Pick or propose a [GitHub issue](https://github.com/jkcg-learning/raksha-bank/issues) and follow [CONTRIBUTING.md](CONTRIBUTING.md).

Git is enough to get the documents. Python 3.10+ runs the optional local documentation checks. No API key, paid account, application runtime, or dependency installation is needed for this preparation phase.

```sh
python3 scripts/check_docs.py
git diff --check
```

Keep the participant PDF and restricted notes in the ignored `private/` directory. Leave them out of public links, issues and pull requests. The ignore rule also covers numbered downloads of the participant brief.

## What we are planning

The bank will offer a web interface and an autonomous chatbot for guests and signed-in users. The organizers' **master bank** holds the funds, executes operations, and supplies the scoring records. Raksha Bank must protect each user's access token and use the token of the user an operation acts for.

The brief specifies 10 clients (five standard and five premium), one advisor, and one admin. Confirmed operations include IBAN retrieval, transfers, and creating and modifying scheduled transactions. The complete operation list, API, permission details, and service thresholds are still pending.

| Document | Purpose |
| --- | --- |
| [Hackathon brief summary](docs/HACKATHON.md) | Confirmed facts, schedule, and game boundaries |
| [Product and MVP plan](docs/PRODUCT.md) | Permission matrix, proposed acceptance checks and unknowns |
| [Event-day checklist](docs/EVENT_DAY.md) | Account readiness, build milestones and registration by 13:30 Paris time |
| [Match playbook](docs/PLAYBOOK.md) | Red and Blue pool schedules, score checks, incident response and handoffs |
| [Team](docs/TEAM.md) | Proposed responsibilities, backups and how to join |
| [Contributing](CONTRIBUTING.md) | Issues, branches, pull requests, and checks |
| [Security](SECURITY.md) | Private reporting and token-handling expectations |
| [Agent instructions](AGENTS.md) | Engineering rules for future implementation |

## Decisions still needed

The team will confirm the application stack, repository layout for application code, hosting provider, model provider, authentication contract, and master-bank integration after receiving the event-day specification. No API endpoints, transfer limits, scoring formulas, or costs are assumed here. A live demo URL and app setup commands will be added when they have been implemented and verified.

Anyone can read, clone, fork, or propose a pull request. Direct write access requires a repository owner's invitation; no invitations have been sent. Team details will be added later.

Released under the [MIT license](LICENSE), with initial attribution to **Raksha Bank team**.
