# Application build handoff

Branch: `feat/bank-app`. Tracking issue: [#3](https://github.com/jkcg-learning/raksha-bank/issues/3).

This is a work-in-progress handoff requested by the owner so teammates can contribute. The approved build is React/TypeScript/Tailwind, FastAPI/Python, PostgreSQL, Mistral API, and an emerald/navy/ivory interface. MIT attribution remains Raksha Bank team. Repository visibility has not been changed.

## Included now

- Responsive landing, signup/login, client dashboard, transactions, transfer review, scheduled payments, profiles, documents, advisor selection, admin user management, and chat UI.
- FastAPI routes and master-bank adapter, encrypted server-side tokens, Argon2id passwords, opaque browser sessions, CSRF/origin checks, and server-side role/ownership guards.
- Persistent transfer drafts and stable confirmation idempotency keys, plus Mistral intent classification and server-controlled invoice parsing and confirmation.
- Browser-safe TypeScript contracts and a frontend dependency lockfile.

## Verified so far

- Frontend production build passed once.
- Read-only calls to the real master bank confirmed the supplied credentials and account/profile/admin response shapes.
- The first lint/typecheck pass found one unused UI import and three Python typing issues. Fixes are included but re-verification is pending.

## In progress; not ready to deploy

- Local environment/setup commands, Dockerfiles and Compose, PostgreSQL bootstrap, CI for application code, and accurate application onboarding.
- Backend tests for roles, cross-account access, document ownership, invoice parsing, CSRF, and confirmation replay; frontend/browser verification.
- Live Mistral tests, safe signup-user integration checks, upstream failure handling, and a final security review.
- Updating preparation-only README, product documents, and AGENTS.md to reflect the approved implementation phase.

The presence of a screen or route is not evidence that its end-to-end behavior has passed. No live website is deployed. The existing documentation CI does not verify the application.

## Teammate starting points

```sh
git clone https://github.com/jkcg-learning/raksha-bank.git
cd raksha-bank
git switch feat/bank-app
cd frontend
npm ci
npm run build
```

The repository is currently private; the owner must grant access to teammates who do not already have it. No invitations have been sent.

Coordinate ownership before editing shared files. Useful independent follow-ups are backend tests, UI/browser QA, and deployment preparation. Create a separate branch from this branch and target the draft application PR while it is under construction.

## Secrets and real integration

The team sheet and credentials exist only in ignored local configuration. They are not in Git and will not appear after cloning. Obtain game credentials privately from the owner. Never copy them into source, chat context, browser bundles, issues, or logs. The Mistral allowance is EUR 10; hosting and deployment are pending owner approval.

Integration sources:

- [Master-bank integration guide](https://bank.kyber.vc/kit/README.md)
- [Complete required behavior and sixteen organizer checks](https://bank.kyber.vc/kit/bank-specification.md)
- [Master-bank OpenAPI](https://bank.kyber.vc/kit/openapi.json)

Use only authorized read-only checks on original game users. Mutating integration tests must use dedicated signup users, never original users during play. The master bank deliberately does not enforce internal role permissions: every route and chatbot action must retain the application's guards.
