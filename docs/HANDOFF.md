# Application build handoff

The [application work](https://github.com/jkcg-learning/raksha-bank/issues/3) and payment review changes landed on `main` through PRs #6 and #9. Branch from the latest `main`. The app uses React, TypeScript, Tailwind, FastAPI, PostgreSQL and Mistral.

## Included now

- Responsive landing, signup/login, client dashboard, transactions, transfer review, scheduled payments, profiles, documents, advisor selection, admin user management, and chat UI.
- FastAPI routes and master-bank adapter, encrypted server-side tokens, Argon2id passwords, opaque browser sessions, CSRF/origin checks, and server-side role/ownership guards.
- Persistent transfer drafts and stable confirmation idempotency keys, plus Mistral intent classification and server-controlled invoice parsing and confirmation.
- Browser-safe TypeScript contracts and a frontend dependency lockfile.

## Local checks

Run from the repository root in a POSIX shell. Verified with Python 3.13, uv, Node.js 22.23 and npm 10. Dependency installation needs registry access. Tests use synthetic data and require no banking credentials or model key.

```sh
python3 scripts/check_docs.py
git diff --check
cd backend
uv venv --python 3.13 .venv
uv pip install --python .venv/bin/python -e '.[dev]'
.venv/bin/ruff check raksha tests
.venv/bin/mypy raksha
.venv/bin/python -m pytest -q
cd ../frontend
npm ci --ignore-scripts --no-audit --no-fund
npm run lint
npm run typecheck
npm test
npm run build
```

Create the virtual environment only on first setup. The backend tests exercise payment reviews, session and role checks, invoice parsing and upstream errors. Frontend tests exercise the API client and receipt handling. The GitHub documentation workflow checks text and local links only.

## Guest-only smoke check

Use a clean checkout without local env files. From the repository root, start the API with a disposable encryption key, an isolated SQLite file, and no usable upstream services. The temporary database is for this check only. Stop the process before starting another run.

```sh
cd backend
mkdir -p ../private
export TOKEN_ENCRYPTION_KEY="$(.venv/bin/python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())')"
export DATABASE_URL="sqlite:///$(mktemp "$PWD/../private/guest.XXXXXX")"
export MASTER_BANK_URL="http://127.0.0.1:1"
export MASTER_SYSTEM_TOKEN="" MISTRAL_API_KEY=""
.venv/bin/python -m uvicorn raksha.main:create_app --factory --host 127.0.0.1 --port 8000
```

In a second terminal at the repository root, start the loopback-only web server.

```sh
cd frontend
./node_modules/.bin/vite --host 127.0.0.1 --port 5173 --strictPort
```

Visit [the local app](http://127.0.0.1:5173/). Vite proxies `/healthz` and `/api` to FastAPI. Expect a healthy database, a guest session, an unavailable assistant and a sign-in requirement for account data. Stop both processes after checking. The guest check does not exercise signup or real banking.

## Before deployment

- Verify the full organizer checklist, browser journeys, PostgreSQL locking and bootstrap in an approved test environment. Obtain separate approval for deployment and any model spending.
- Verify integration response shapes and reconcile ambiguous transfers with authoritative records. The same unresolved review cannot be confirmed or cancelled again. A new review is a separate operation.
- Add application CI and verify release and rollback procedures. Run the [match checks](PLAYBOOK.md#service-checks) after any authorized deployment.

## Secrets and real integration

Obtain game credentials privately from the owner. Keep the team sheet and secrets out of Git, chat context, browser bundles, issues and logs. The configured Mistral ceiling is EUR 10. Hosting, deployment and spending require owner approval.

### Organizer integration references

- [Master-bank integration guide](https://bank.kyber.vc/kit/README.md)
- [Complete required behavior and sixteen organizer checks](https://bank.kyber.vc/kit/bank-specification.md)
- [Master-bank OpenAPI](https://bank.kyber.vc/kit/openapi.json)

Use only authorized read-only checks on original game users. Mutating integration tests must use dedicated signup users, never original users during play. The master bank leaves internal permissions to each team. Every route and chatbot action must retain the application's guards.
