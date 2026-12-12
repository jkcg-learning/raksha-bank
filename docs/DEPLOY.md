# Deployment: single-VM alternative (Caddy)

> **Status:** This is the alternative from teammate PR #10. The chosen host is a managed platform; see [DEPLOYMENT.md](DEPLOYMENT.md). `deploy/Caddyfile` is kept for a VM fallback, but `compose.yaml` on `main` still uses the nginx web image, not a Caddy service. Wire Caddy in before using this path. The commands below describe PR #10's compose layout and are unverified against `main`.

Tracking issue: [#8](https://github.com/jkcg-learning/raksha-bank/issues/8). Nothing is deployed yet. Provisioning, spending, and going live need explicit owner approval.

## Shape

Three containers from [compose.yaml](../compose.yaml):

| Service | Role | Exposed |
| --- | --- | --- |
| `web` | Caddy: serves the built React site and proxies `/api/*` and `/healthz` to the API; terminates TLS in production | Yes, the only public service |
| `api` | FastAPI on uvicorn, non-root | No, Compose network only |
| `db` | PostgreSQL 17 | No |

Website and API share one origin, which the session cookie, CSRF token, and Origin checks require. Caddy replaces any client-supplied `X-Forwarded-For` with the real peer address, and uvicorn trusts it only because port 8000 is never published. This keeps the API's per-client login, sign-up, and chat rate limits per visitor instead of shared by everyone behind the proxy. **Never publish the API port.**

## Run locally

Requires Docker with Compose v2.

```sh
cp .env.example .env
# Fill POSTGRES_PASSWORD and TOKEN_ENCRYPTION_KEY using the commands in .env.example.
# Add MASTER_SYSTEM_TOKEN and the selected provider key (see LOCAL.md) for sign-up and the chatbot.
docker compose up --build -d
docker compose --profile setup run --rm bootstrap   # import original users from private/bootstrap.json
```

Open <http://localhost:8080>. The bootstrap import makes read-only `/v1/me` and profile calls and skips usernames already imported. The credentials file is mounted only into that short-lived container and must be readable by its non-root user.

Without Docker, for development: run the API with `uvicorn raksha.main:create_app --factory --port 8000` from `backend/` (environment as in `.env.example`, `DATABASE_URL` pointing at a PostgreSQL instance), and `npm run dev` in `frontend/`; Vite proxies `/api` to port 8000.

## Verify

```sh
curl -fsS http://localhost:8080/healthz          # {"status":"ok"}
curl -fsS http://localhost:8080/api/session      # returns csrf_token and chat_available
docker compose logs --tail 50 api
```

Verify that `chat_available` is true and guest signup guidance works. When `model_configured` is false, [basic banking help](CHAT_SECURITY.md#banking-help-without-a-model-key) handles common questions. Then walk through the sixteen organizer checks in a browser with a dedicated sign-up user. Never test transfers with original users during a half.

## Go public

Recommendation: one small Linux VM in an EU region with a public IPv4 address, Docker installed, and a DNS name pointing at it. Caddy obtains the TLS certificate automatically. This keeps every patch a `git pull && docker compose up --build -d` on the machine, with no platform-specific configuration. A managed platform also works if it supports multiple containers and a private network for the API and database; then confirm how it forwards client addresses before relying on rate limits.

Set in `.env` on the server:

```sh
SITE_ADDRESS=bank.example.org
ALLOWED_ORIGINS=https://bank.example.org
SECURE_COOKIES=true
HTTP_PORT=80
HTTPS_PORT=443
```

Open ports 80 and 443 only. Confirm from a phone on mobile data that the home page loads in under 10 seconds, then register the address on the game website.

## Patch and roll back

- Patch: `git pull && docker compose up --build -d`. The database and Caddy certificate volumes persist across rebuilds.
- Roll back: `git checkout <last-good-commit> && docker compose up --build -d`.
- Each rebuild briefly restarts the API. Organizer checks that hit the bank while it is down fail, so batch fixes and avoid restarts during check runs where possible.

## Not yet verified

- The container images were not built: the Docker daemon was not running on the preparing machine. The API start command, `/healthz`, guest session creation, cross-origin write rejection, and the production frontend build were verified outside containers.
- Caddy configuration has not been run.
- Python dependencies are version ranges, not a lockfile; a rebuild can pick up newer releases.
