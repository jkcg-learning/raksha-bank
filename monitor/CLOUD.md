# Private cloud monitoring

The operator view stays on the laptop at [127.0.0.1:8765](http://127.0.0.1:8765). Each observed API process sends a bounded, sanitized snapshot to a separate private collector. The dashboard reads that collector and checks the public bank homepage and readiness independently. The normal bank entry point and Compose stack do not start a collector or send telemetry.

This is an opt-in deployment change. The team operating the host must approve it and supply a private route with verified HTTPS from both the API and the laptop. Never route the collector through the public bank or expose the dashboard. Keep secrets in the respective service secret stores. Do not copy the bank environment to the laptop or collector.

## Shared team overview

Use the full HTTPS link from the deployment owner. It works without a bank or Railway account, even while the operator laptop is off. Anyone with the link can see the totals for 24 hours from issuance. Use **Copy team link** for private distribution. Keep the link out of issues, logs and screenshots. The bare page has no measurements.

The separate `team-overview` service reads the collector over verified private HTTPS every five seconds and checks the public homepage and readiness every 30 seconds. Only the summary reaches the browser. It includes signal counts and explanations, worker totals, latency and HTTP outcomes. The service omits sample rows, request and worker identifiers, spans, balances, model spending and bank credentials. Visitor refreshes read the same cached snapshot. Missing coverage clears the measurements, and partial coverage marks unobserved matches as incomplete.

## Team operations

The same web service serves a separate, read-only operations page at `/operations`. The complete operations link works on a teammate’s computer without a bank login, local process or SSH connection. Only share it privately with people authorized to see request patterns and the application budget estimate. The overview link cannot open this view.

The team page and the laptop Cloud view use the same monitoring engine, renderer and five-minute security rules. The team service polls the collector once for both pages. It checks bank readiness independently of laptops. Times and probe histories can differ. The cloud page has no local environment switch or controls that run active guest chat checks.

- **Metrics** includes requests, server error rate, p95 and flagged signal count. Expand a row for meaning and response guidance.
- [**Request outcomes**](README.md#reading-request-outcomes) groups the retained traces and links to matching logs. The five-minute transfer and chat totals can exceed that sample. Verify uncertain bookings privately. The view reports recent coverage gaps and distinguishes safeguards from other chat errors using existing redacted signals.
- **Logs** filters the latest 40 sanitized rows by signal. Select a row to open **Traces**. A trace shows elapsed request time and up to 12 completed identity, bank, model or payment stages. The viewer replaces worker and trace identifiers with temporary aliases. It excludes payloads, user identifiers, IPs, cookies, URLs, credentials and provider errors.
- **Automatic protection**, **Reporting API workers**, **Service response**, **Guest chat**, **Application traffic**, **Model usage** and **Alerts & recovery** have the same meaning as in the local Cloud view. Guest checks stay disabled. Status history lives in the monitoring process and resets on restart.

Issue an independent grant with the procedure below, using `MONITOR_OPERATIONS_GRANT` and the path `/operations#`. Use a fresh value unrelated to the summary link. Reusing the same digest disables operations access. Revoke each grant independently. The operations endpoint is `GET /activity`. It accepts only the operations grant and never proxies the collector.

### Publish and revoke

Build [the team image](Team.Dockerfile) from the repository root. In a deployment copy for first setup only, set `publishTeamView` to false to reserve the empty service. Review the [infrastructure plan](../docs/DEPLOYMENT.md#change-infrastructure) before every apply. Check that the only changes are for `team-overview`. Use the committed configuration for publication. The viewer inherits only the collector read credential and public certificate by reference.

Create a separate link using 32 cryptographically random bytes encoded as unpadded URL-safe base64. Keep the original value in the owner’s private share file. Set `MONITOR_TEAM_GRANT` via `railway variable set MONITOR_TEAM_GRANT --stdin --service team-overview` to the Unix issue time, a colon and the lowercase SHA-256 hex digest of the encoded value. Use `--skip-deploys` during initial provisioning. Supply the original value only in the URL fragment after `/#`. The page sends it to the same origin in the authorization header, outside the URL path and query. The server validates the digest and expiry on every request.

Rotate the grant and redeploy this service to replace a link. To revoke access early, set it to `disabled` by stdin and verify that the previous link no longer works. A missing or malformed grant disables measurements. Expiration stops polling but does not deprovision the metered service. The viewer health check tests the web process. Verify **Connected** and a fresh snapshot through the complete link separately.

## Start with public checks

The approved [Railway origin](../docs/DEPLOYMENT.md) can be checked without credentials. With the local observer on port 5174, this starts both views on the same laptop. Replace the loopback port if your web server uses another one. Omit the local target and `--telemetry` to watch only the hosted site.

```sh
.venv/bin/python -m monitor --target http://127.0.0.1:5174 --telemetry --cloud https://raksha-bank-production.up.railway.app --public-only
```

Select **Local** or **Cloud** above the status banner. Both checks run in the background. **Public checks only** means the monitor only calls the public homepage and readiness endpoint for that bank. It cannot see security events, model usage or protection scans. No internal measurements are copied between views. Remove `--public-only` only after configuring the private reader.

## Let teammates follow the hosted bank

Each teammate can run the viewer from the repository root with Python 3.12+ and the [monitor dependencies](README.md#preview-with-no-game-credentials). Only the Python environment and locked Python requirements are needed for cloud viewing. No local bank, model, Node build or bank credentials are required.

```sh
.venv/bin/python -m monitor --cloud https://raksha-bank-production.up.railway.app --public-only
```

Open [Cloud on this computer](http://127.0.0.1:8765/?environment=cloud). Each copy checks the site independently about every 30 seconds. **Service response** appears first in this mode. The **Last public check** time applies to those probes. **No data** for a security signal means it has no measurements.

The browser refreshes every three seconds. Closing the tab leaves the process running. Sleeping the laptop or stopping the command stops that viewer and its probes. Keep the loopback port private. Sharing its URL only points colleagues at their own machines.

For a shared view of internal activity, complete the [activation handoff](#activation-handoff) once. Give authorized operators private network access and configure only the reader settings on their machines. Run the same command without `--public-only`. They will read the same worker snapshots. Their probe histories and alert transitions remain local. The collector can receive updates while all laptops are offline. It cannot backfill a durable per-request history.

## Configuration by process

| Setting | API worker | Private collector | Operator laptop |
| --- | --- | --- | --- |
| `MONITOR_BANK_ORIGIN` | Bank HTTPS origin | Same origin | Supply with `--cloud` |
| `MONITOR_COLLECTOR_URL` | Collector HTTPS origin | — | Same collector |
| `MONITOR_WRITE_TOKEN` | Required | Required | — |
| `MONITOR_READ_TOKEN` | — | Required | Required |
| `MONITOR_EXPECTED_WORKERS` | — | Minimum reporting processes, 1–16, default 1 | — |
| `MONITOR_CA_FILE` | Optional trusted CA bundle | — | Optional trusted CA bundle |
| `MONITOR_CERT_PEM` | Alternative to CA file | Server certificate | Alternative to CA file |
| `MONITOR_KEY_PEM` | — | Private TLS key for inline certificate | — |

Use independent, randomly generated URL-safe tokens, each with at least 32 random bytes (43–128 unpadded characters). Use a dedicated collector and new keys per environment. No URLs may include credentials, paths, query strings or fragments. The collector and bank must have different origins. Clocks must be synchronized.

## Railway rollout

The [Railway configuration](../.railway/railway.ts) targets one collector in the API region. Review a new redacted `railway config plan` for each step. Stop if unrelated resources change. Apply each reviewed plan to the intended project and environment only. The committed `monitorStage()` returns `connected`. Use a temporary deployment copy for earlier steps.

1. For a new installation only, select `provision` to create the empty private service. Configure dedicated variables with `railway variable set NAME --stdin --service SERVICE --skip-deploys`. Never use the bank key. The collector gets the TLS pair as multiline PEM, a write token and a different read token. The API gets only the public certificate and write token. Use a dedicated self-signed certificate with DNS name `collector.railway.internal` and IP address `127.0.0.1` for the forwarded reader. Renew before expiration.
2. Select `collect` to attach the collector image. Check that it starts on port 8443 without a public domain. The entry point writes PEM values to temporary files with mode 0600. It also supports the file-based configuration below. Use only one configuration source.
3. Select `connected` to switch the API factory. Verify API readiness and look for a fresh `monitor_snapshot_accepted` in the collector deployment logs. It appears at most once per minute after an authenticated, valid update. It contains no request data. Verify the reader separately.
4. To roll back the API, select `collect` and verify the preview restores the image start command and removes only the two routing settings. Keep the collector and its secrets in place. Never use `provision` for rollback.

### Team access

Operators with authorized [Railway port forwarding](https://docs.railway.com/cli/ssh) can use the private collector **service instance ID** from the Railway command palette. Keep the following connection open in a separate terminal, substituting that ID. Verify the SSH host identity through a trusted channel.

```sh
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:18443:127.0.0.1:8443 "${COLLECTOR_INSTANCE_ID:?Set the collector instance ID}@ssh.railway.com"
```

Set `MONITOR_COLLECTOR_URL=https://127.0.0.1:18443`, `MONITOR_CA_FILE` to the verified collector certificate path and `MONITOR_READ_TOKEN` through the operator secret store. Use the cloud viewer command above without `--public-only`. The dashboard stays on the laptop. Never distribute write credentials, the TLS key or bank variables. Closing the forward stops private viewing on that laptop. Collection continues.

## Activation handoff

Merging this code does not create a service, trust route or token. The production API image contains the exporter modules. Its existing startup command remains unchanged. On Railway, follow the [infrastructure review process](../docs/DEPLOYMENT.md#change-infrastructure). Use the approved secret channel for variables and keep keys out of deployment plans, shell arguments and Git.

1. Prepare an independently reachable **private** HTTPS origin with the deployment owner. A cloud-internal hostname alone is insufficient for a laptop. Use an approved private network connection with DNS and certificate validation. Keep the collector separate from public Nginx routing.
2. The [collector image](Dockerfile) builds from the repository root. Supply readable TLS certificate chain and key files at runtime, with paths in `MONITOR_CERT_FILE` and `MONITOR_KEY_FILE`. It defaults to port 8443. Set `MONITOR_HOST` to `::` for an IPv6 listener. Do not mount host credential directories. The image has no bank package, model keys or database access.
3. Configure the writer on each reporting API process. For the existing [production API image](../backend/Dockerfile), an approved start-command override replaces only `raksha.main:create_app` with `monitor.cloud:create_observed_app`. Preserve the existing host, port, access-log and shutdown settings. The default factory is the rollback path.
4. Configure the operator reader and run `--once` against the bank origin. Verify that **Connected** and the expected worker count appear. Confirm a fresh guest session in the correct environment appears in **Logs**. Rehearse a disconnect in isolation and confirm the view clears before relying on alerts.

### Private protocol

- The observed API publishes a JSON [Frame](pool.py) to `PUT /v1/snapshots` in the background. Success returns 204. A failed export never retries a bank operation. There is no inbound command channel.
- The private collector uses `monitor.cloud:create_collector`. Run **one** process per environment. It holds the latest snapshot per worker in memory. Multiple collector replicas would split the data. A collector restart starts an empty window.
- `GET /v1/snapshots` returns the pooled [View](pool.py) to the reader. Both operations require verified HTTPS and a role-specific bearer credential. Clients do not follow redirects. Missing or incorrect credentials return 401. Invalid JSON or schema returns 400, incorrect media type 415 and incompatible, replayed or excess snapshots 409. No endpoint is added to the bank.
- The operator can append `--cloud https://bank.example.org` to a loopback `--target` command, or run cloud monitoring alone. Set the reader environment above first. Keep `--telemetry` for the local file only. Cloud mode never runs paid guest checks.

```sh
.venv/bin/python -m monitor --cloud https://bank.example.org --once
.venv/bin/python -m monitor --target http://127.0.0.1:5174 --telemetry --cloud https://bank.example.org
```

## Data and coverage

Workers replace the previous five-minute snapshot about every five seconds. The collector rejects unknown fields, wrong bank fingerprints, repeated or older snapshots, invalid counters and payloads over 256 KiB. Workers expire after 20 seconds. Counts are summed once per reporting worker. P95 is recomputed from pooled integer timings. The usage meter is read once from the latest snapshot because all replicas share a database. The latest 40 request timelines are retained across reporting workers.

Security thresholds apply to combined counts. Balance comparisons remain local to each process. Requests handled by different replicas can leave gaps in that check. A missing worker limits coverage. Process churn can temporarily raise the worker count until previous snapshots expire. There is no durable incident archive. Review [the observer limits](README.md#what-the-dashboard-retains) before relying on the sample.

**Partial coverage** shows only fresh workers. Zero matches become **Incomplete** and missing data cannot clear a prior alert. A failed poll, invalid origin, stale snapshot or rejected credential removes the cloud measurements. Loss and recovery appear in the session event history. The guard panel uses the oldest reported scan, shortest review interval and totals across reporting processes. Each bank process assesses its own protection window in memory. The collector cannot change its decisions.

The [image checks](../.github/workflows/monitor-images.yml) build both images and inspect their routes with synthetic configuration and networking disabled. The monitor test suite also runs two synthetic ASGI workers over loopback HTTPS using temporary credentials. These checks do not certify a hosted private connection.
