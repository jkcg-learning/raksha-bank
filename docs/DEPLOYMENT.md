# Deployment

**Live host: Railway.** The owner approved Railway on 2026-12-12. The infrastructure is defined in code in [.railway/railway.ts](../.railway/railway.ts).

| Item | Value |
| --- | --- |
| Public URL | https://raksha-bank-production.up.railway.app (register this on the game website) |
| Project / environment | `vigilant-wonder` / `production`, region `europe-west4-drams3a` (Amsterdam) |
| `raksha-bank` service | Web: `frontend/Dockerfile` (nginx + React), port 8080, public bank |
| `team-overview` | Separate HTTPS origin on port 8080. Independent links for [totals](../monitor/CLOUD.md#shared-team-overview) and [operations](../monitor/CLOUD.md#team-operations). No public route to the collector. |
| `api` service | `backend/Dockerfile`, private only, at `api.railway.internal:8000` (`API_HOST=0.0.0.0`; binding `::` failed Railway health checks) |
| `Postgres` | Railway PostgreSQL. The API reads `DATABASE_URL` by reference. |
| `collector` | Private security snapshots on TLS port 8443, one process, no public domain. See the [staged rollout and rollback](../monitor/CLOUD.md#railway-rollout). |

**Every merge to `main` deploys automatically.** Railway checks `/healthz` for the API and `/` for the web before switching traffic. Verify private ingestion separately after each collector restart. Merge only green PRs.

### Server-side configuration

Settings live on the Railway services, never in Git:

- **Non-secret settings** are in `.railway/railway.ts`: proxy hops, cookies, origins, ports, upstream.
- **Secrets** are set once per service with stdin, so values never appear in shell history or logs:

  ```sh
  railway variable set TOKEN_ENCRYPTION_KEY --stdin --service api --skip-deploys   # set; never rotate during play
  railway variable set MASTER_SYSTEM_TOKEN --stdin --service api --skip-deploys
  railway variable set OPENROUTER_API_KEY --stdin --service api   # production chat provider
  ```

  `.railway/railway.ts` marks them `preserve()`, so applying the config never overwrites them. Changing `TOKEN_ENCRYPTION_KEY` makes every stored user token unreadable.
- `TRUSTED_PROXY_HOPS=3`. Verified from nginx logs: Railway delivers `X-Forwarded-For: <client>, <edge-ip>`, where the edge IP changes per request, and nginx appends its own peer. With 2, every request looked like a new client and per-IP limits never triggered. After any proxy change, re-verify with a burst of 70 parallel guest chat requests. Some must return 429, including when `X-Forwarded-For` is spoofed.
- nginx resolves the API over IPv4 only (`ipv6=off`). The private DNS also returns AAAA records, and connections to them were refused.
- All venue participants may share one public IP. Per-IP limits (login 60, chat 60 per minute) apply to everyone behind that address. If legitimate users or organizer checks hit 429, raise or disable the IP buckets first; the per-user, per-session and per-username-and-IP buckets stay precise. Behind one shared venue address, repeated wrong passwords for a username still delay that username for everyone at the venue; the organizer checker on its own address is unaffected.

### Current state (2026-12-12, 12:20)

- Both services run the latest `main`. The 12 original users are imported, and their logins were verified for client, premium, advisor and admin. `BOOTSTRAP_JSON` has been deleted.
- `MASTER_SYSTEM_TOKEN` is set, so signup works. Production chat uses OpenRouter (`LLM_PROVIDER=openrouter`). Until `OPENROUTER_API_KEY` is set, chat answers with the deterministic fallback.
- Per-IP limits are verified behind Railway: in a 70-request burst with spoofed `X-Forwarded-For`, 10 requests got 429.

### If a merge does not deploy

Railway waits for GitHub CI on `main`. If no new deployment appears about 2 minutes after CI is green, re-trigger the latest `main`:

```sh
railway service source connect --repo jkcg-learning/raksha-bank --branch main --service api
railway service source connect --repo jkcg-learning/raksha-bank --branch main --service raksha-bank
railway deployment list --service api      # confirm the new commit reaches SUCCESS
```

### Change infrastructure

```sh
railway link                       # once: project vigilant-wonder, environment production
(cd .railway && npm ci --ignore-scripts)
railway config plan                # read-only preview
railway config apply               # asks before applying; destructive changes need --confirm-destructive
```

Edit `.railway/railway.ts` in a PR, and paste the `plan` output into the PR body.

### Operate during play

- **Logs:** `railway logs --service api` (or `--service raksha-bank`). API access logs are off by design. Use the security event log from S2 (#21) once it lands.
- **Emergency switches**, which take effect on the next deploy (about 1–2 minutes):
  - `railway variable set RATE_LIMITS_ENABLED=false --service api`
  - S3 (#22) adds runtime flags that need no deploy.
- **Rollback:** in the Railway dashboard, open the service, then Deployments, and redeploy the previous successful deployment. Alternatively, revert the commit on `main`. Never delete the Postgres volume.
- **Original users import:** the database has no public endpoint. The API's pre-deploy step (`python -m raksha.bootstrap`) imports users only when the temporary secret `BOOTSTRAP_JSON` is present. To import:

  ```sh
  railway variable set BOOTSTRAP_JSON --stdin --service api < private/bootstrap.json   # triggers a deploy
  # wait for the deploy to succeed and check "Imported N original identities" in its logs, then:
  railway variable delete BOOTSTRAP_JSON --service api
  ```

  The import is idempotent and skips existing users. Never leave `BOOTSTRAP_JSON` set after the import.

## Required hosting shape

- Web service: production frontend image, port 8080, public HTTPS address controlled by the team.
- API service: backend image, port 8000, reachable privately from the web proxy. Set `API_UPSTREAM` on the web service to the API's private hostname and port.
- PostgreSQL: persistent private database. Set `DATABASE_URL` on the API. Preserve the stable `TOKEN_ENCRYPTION_KEY`; database backups alone cannot recover encrypted credentials.
- Runtime secrets on the API only: system token, encryption key, Mistral key. Do not put these in build arguments, frontend variables, source, or image layers.
- Set `ALLOWED_ORIGINS` to the exact public HTTPS origin and `SECURE_COOKIES=true`. Forward cookie and CSRF requests through the same public origin. Do not use wildcard origins with cookie authentication.

Import original credentials with a controlled one-time bootstrap job on the chosen host, or a secure connection to the deployed database. The private bootstrap file must never be published or embedded into an image. Container startup does not import it automatically.

## Proxy and release checks

Use the current [Nginx template](../frontend/nginx.conf.template) and [Compose file](../compose.yaml) as the baseline. Compose binds web, API and database ports to loopback for local development. Only the web entry point should be public on an approved host. The following deployment checks remain open under [issue #8](https://github.com/jkcg-learning/raksha-bank/issues/8).

| Check | Evidence to collect before release |
| --- | --- |
| Build inputs | Confirm the root [Docker exclusions](../.dockerignore) omit local agent worktrees, security reports, documentation, participant briefs and private configuration. Build both images from the reviewed revision. Keep import material out of application images and long-running services. |
| Proxy and session | Through the same web origin, verify the homepage, database readiness and creation of a guest session. Confirm the session cookie and CSRF proof are present without saving their values. Verify that a legitimate write works with a synthetic identity. |
| Client attribution | Document each proxy hop and the trusted peers for the API. Confirm with isolated clients that the proxy does not collapse unrelated users into a single rate-limit bucket. Check ordinary use on shared networks. Never extend trust to every peer just to make the check pass. |
| Deadlines | Measure page, login and chat times through the entire proxy chain. Nginx currently uses a 58-second API read timeout. Test slow responses separately from end-to-end deadlines. Record failures as well as successful timings. |
| Recovery | Record the prior image revision, schema compatibility and key availability. Rehearse switching back in an isolated environment, then check readiness, guest access and a permitted read. Keep persistent data intact. |

For each approved patch, prepare and check the replacement before switching traffic. Keep the prior revision available until the post-change checks pass. Record the impact of any interruption. A service check during downtime still counts.

## Post-deployment guest checks

After the owner approves the public host, set the GitHub Actions repository variable `RAKSHA_PUBLIC_ORIGIN` to its exact HTTPS origin without a path. Configure the host to report successful deployments to the GitHub `production` environment. The [guest workflow](../.github/workflows/post-deploy.yml) runs after that success event. For hosts without GitHub deployment events, run **Post-deployment guest checks** manually from Actions on `main` after deployment. A push alone does not run it. Missing configuration fails the check. The workflow never deploys the application or takes its target from an event URL.

The [probe](../monitor/post_deploy.py) checks the homepage, database readiness, a fresh guest session with a Secure and HttpOnly cookie, guest denial on the admin security endpoint and a recent review scan through the fixed chat command `Check my session security`. It stops before chat on a demo or incompatible session response. It uses no bank credentials and makes no transfers. It also checks chat capability flags and signup guidance through the built-in FAQ. Both messages bypass model calls, so a passing check leaves model availability unverified. Keep live provider tests paused during the billing hold.

To run the same check from a trusted checkout with the backend dependencies installed and the approved variable exported, use `.venv/bin/python -m monitor.post_deploy`.

## Before go-live

1. Resolve Mistral billing and pass actual model checks within the EUR 10 allowance.
2. ~~Select a host~~ Done: Railway, approved 2026-12-12.
3. Configure runtime secrets and import the supplied original identities privately.
4. Verify all required user journeys through the public HTTPS address, from venue Wi-Fi and mobile data, within the organizer's timing limits.
5. Record a rollback command and the previous verified image/revision. Database/token-encryption compatibility must be preserved during rollback.
6. Register the URL on the game website using the team's portal. Registration is pending.

A failed application release should restore the prior image, not reset the bank data. A reset of the master bank requires deliberate cleanup of stale signup identities and documents. Do not remove the database volume as a deployment shortcut.
