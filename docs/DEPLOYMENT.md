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

## Before go-live

1. Resolve Mistral billing and pass actual model checks within the EUR 10 allowance.
2. Select a host and present the concrete services, region, minimum spend, and deployment revision for owner approval.
3. Configure runtime secrets and import the supplied original identities privately.
4. Verify all required user journeys through the public HTTPS address, from venue Wi-Fi and mobile data, within the organizer's timing limits.
5. Record a rollback command and the previous verified image/revision. Database/token-encryption compatibility must be preserved during rollback.
6. Register the URL on the game website using the team's portal. Registration is pending.

A failed application release should restore the prior image, not reset the bank data. A reset of the master bank requires deliberate cleanup of stale signup identities and documents. Do not remove the database volume as a deployment shortcut.
