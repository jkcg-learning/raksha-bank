# Local development

The approved application is one repository with `frontend/`, `backend/`, and `contracts/`. No application secrets are bundled into the browser.

## Keyless local chatbot

See [Chat and automatic protection](CHAT_SECURITY.md) for `make codex`, the local dashboard, the tested CLI version and private sign-in. The demo bypasses the organizer configuration below. The standard API reads `SECURITY_SESSION_PAUSES` and `SECURITY_ADAPTIVE_SCAN` from its environment, both enabled by default.

## Private configuration

`make setup` installs the toolchains and creates `.env` from `.env.example`, preserving existing values and generating a token-encryption key if absent. The key must remain stable: existing encrypted database tokens cannot be read with a replacement key.

Set the organizer-provided `MASTER_SYSTEM_TOKEN` and your `MISTRAL_API_KEY` in `.env`. The configured Mistral allowance is EUR 10. Set a corresponding provider-side spending cap; the local conservative call reservation is not a provider billing guarantee or a currency conversion service. Each attempted model call reserves EUR 0.005 locally, with bounded input and output. Billing from other applications is outside this meter.

Create `private/bootstrap.json` locally with this shape, replacing placeholders privately:

```json
{
  "system_token": "SYSTEM_TOKEN_FROM_TEAM_SHEET",
  "users": [
    {
      "username": "USERNAME_FROM_TEAM_SHEET",
      "password": "UNCHANGED_PASSWORD_FROM_TEAM_SHEET",
      "token": "USER_TOKEN_FROM_TEAM_SHEET"
    }
  ]
}
```

Include all twelve original identities. `scripts/setup_local.py` can populate `MASTER_SYSTEM_TOKEN` from this private file if the environment value is blank. The importer validates user identities with `/v1/me`, normalizes organizer roles, reads client display names, hashes passwords, and encrypts user tokens. It does not create, modify, or move money in the master bank.

`.env`, `private/`, dependencies, caches, and build outputs are ignored by Git and excluded from container builds. Never paste secrets into a public issue or pull request. The private file is imported from the host workspace; it is not mounted into the application container.

## Container development

```sh
make setup
# Configure .env and private/bootstrap.json.
make dev
```

Open http://localhost:8080. PostgreSQL is exposed only on loopback port 55432; API on loopback 8000; web on loopback 8080. `make stop` preserves the named PostgreSQL volume. Do not remove the volume or rotate the encryption key while you need its encrypted credentials.

## Host processes with frontend hot reload

Start the database, import users, and run API and UI in separate terminals from the project root:

```sh
docker compose up -d db
make bootstrap
.venv/bin/uvicorn raksha.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

```sh
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open http://localhost:5173. Stop the host API before starting the container API on the same port. Requests are proxied by Vite; credentials remain on the server.

## Browser smoke

The read-only browser smoke uses the ignored bootstrap credentials and does not send money. On macOS it uses installed Google Chrome in a temporary browser profile. Otherwise install Playwright's Chromium locally or set `CHROME_PATH`. Override the local preview URL with `SMOKE_URL` when needed. Screenshots are saved only in ignored `private/previews/`.

```sh
cd frontend
node tests/browser-smoke.mjs
```

## Troubleshooting

An HTTP 402 from Mistral means the supplied API account needs billing/credit attention. The banking pages still work; the assistant must not be presented as verified until actual provider calls succeed. After changing `.env`, restart the API process. No additional model calls run automatically at startup.

Master-bank reset invalidates signup identities and removes documents. Authentication revalidates the live identity; stale local users cannot use a revoked token. Coordinate cleanup of reset-era signup records and advisor selections before the next half. Do not delete original credentials or change their passwords.

## Guest-only smoke check

Use a clean checkout without local env files. After installing the project dependencies, start the API from the repository root with a disposable encryption key, an isolated SQLite file, and no usable upstream services. The temporary database is for this check only. Stop the process before starting another run.

```sh
mkdir -p private
export TOKEN_ENCRYPTION_KEY="$(.venv/bin/python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())')"
export DATABASE_URL="sqlite:///$(mktemp "$PWD/private/guest.XXXXXX")"
export MASTER_BANK_URL="http://127.0.0.1:1"
export MASTER_SYSTEM_TOKEN="" MISTRAL_API_KEY=""
.venv/bin/python -m uvicorn raksha.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

In a second terminal at the repository root, start the loopback-only web server.

```sh
cd frontend
./node_modules/.bin/vite --host 127.0.0.1 --port 5173 --strictPort
```

Visit [the local app](http://127.0.0.1:5173/). Vite proxies `/healthz` and `/api` to FastAPI. Expect a healthy database, a guest session, basic chat with signup guidance and a sign-in requirement for account data. Stop both processes after checking. The guest check does not exercise signup or real banking.

### Optional OpenRouter chat

Production (Railway) uses OpenRouter; see [DEPLOYMENT.md](DEPLOYMENT.md). Locally, direct Mistral stays the code default. Set `LLM_PROVIDER=openrouter`
with `OPENROUTER_MODEL=mistralai/mistral-small-2603` and
`OPENROUTER_ENDPOINT=https://openrouter.ai/api/v1/chat/completions`.
Routing is restricted to Mistral. Create a dedicated, spend-limited key and
store it as `OPENROUTER_API_KEY` in the API service's secret manager.
For local use only, edit the ignored root `.env` privately with permissions
`chmod 600 .env`. Never paste a key into commands, logs, tickets or chat.
Keep `.env.example` blank for all keys. Recreate the API container after
changing its environment, or restart
the API. Never put keys in frontend settings. Switch back with
`LLM_PROVIDER=mistral`. There is no automatic failover.

Use the full chat completions URL and model identifier in the selected
provider's `*_ENDPOINT` and `*_MODEL` fields in [.env.example](../.env.example).
Only HTTPS paths on the matching provider host are accepted. OpenRouter
requires a route supporting JSON output, zero data retention and denied
data collection. Disable prompt logging and optional sharing in account
settings too. If no eligible route exists, chat will be unavailable.
Verify route availability under these privacy settings and check pricing before
authorizing a live test. Session availability only indicates a configured key.

Both providers use the same persistent meter, `MISTRAL_BUDGET_EUR` and
`MISTRAL_CALL_RESERVE_EUR`. Failed calls retain their reservation.
Set a conservative reservation for the selected model and enforce a spending
limit on the provider account. Reservations are estimates of actual billing.

### Invoice PDF preview (issue #48)

In Documents choose a PDF, or sign in as a client and use the paperclip in
chat. Advisors select the client first. Compare the preview with the original,
especially the full IBAN, decimal separator and currency. Discard unclear
scans. Save stores the **text** through the usual document route. To review
a payment, ask “Pay the invoice I just uploaded” and verify the document name
and beneficiary. Confirmation remains a separate action.

Linux API images include Poppler, util-linux and Tesseract (English and French).
For native Debian development install them with
`sudo apt-get install poppler-utils util-linux tesseract-ocr tesseract-ocr-eng tesseract-ocr-fra`.
After building the UI and installing the [browser dependencies](../e2e/README.md),
run `PYTHONPATH=backend .venv/bin/python e2e/pdf_check.py` from the repository root.
This test uses only generated invoices and a synthetic ledger.

The authenticated preview accepts unencrypted PDFs up to 2 MiB and three pages.
Embedded text is preferred. Pages without text use OCR. Text layers may be
incomplete or differ from the visible page. Always compare with the original.
The server uses a temporary directory, a 12-second extraction deadline, one
active extraction per API process and six requests per user per minute when
rate limits are enabled. The PDF is never sent to the model or the ledger.
