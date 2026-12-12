# Deployment preparation

No host is selected or provisioned. The owner asked for a recommendation after the local app works and requires approval before paid provisioning or deployment. The local preview is not reachable by other teams and does not meet the hackathon's public HTTPS requirement.

The reviewable artifacts are `backend/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf.template`, `compose.yaml`, and the tested dependency lockfiles. The API image runs as a non-root user; the web image uses unprivileged Nginx. Build contexts exclude private files and environment secrets.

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

The [probe](../monitor/post_deploy.py) checks the homepage, database readiness, a fresh guest session with a Secure and HttpOnly cookie, guest denial on the admin security endpoint and a recent review scan through the fixed chat command `Check my session security`. It stops before chat on a demo or incompatible session response. It uses no bank credentials and makes no transfers. The command bypasses model calls, so a passing check leaves model availability unverified. Keep live provider tests paused during the billing hold.

To run the same check from a trusted checkout with the backend dependencies installed and the approved variable exported, use `.venv/bin/python -m monitor.post_deploy`.

## Before go-live

1. Resolve Mistral billing and pass actual model checks within the EUR 10 allowance.
2. Select a host and present the concrete services, region, minimum spend, and deployment revision for owner approval.
3. Configure runtime secrets and import the supplied original identities privately.
4. Verify all required user journeys through the public HTTPS address, from venue Wi-Fi and mobile data, within the organizer's timing limits.
5. Record a rollback command and the previous verified image/revision. Database/token-encryption compatibility must be preserved during rollback.
6. Register the URL on the game website using the team's portal. Registration is pending.

A failed application release should restore the prior image, not reset the bank data. A reset of the master bank requires deliberate cleanup of stale signup identities and documents. Do not remove the database volume as a deployment shortcut.
