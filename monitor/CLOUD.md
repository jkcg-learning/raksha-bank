# Private cloud monitoring

The operator view stays on the laptop at [127.0.0.1:8765](http://127.0.0.1:8765). Each observed API process sends a bounded, sanitized snapshot to a separate private collector. The dashboard reads that collector and checks the public bank homepage and readiness independently. The normal bank entry point and Compose stack do not start a collector or send telemetry.

This is an opt-in deployment change. The team operating the host must approve it and supply a private route with verified HTTPS from both the API and the laptop. Never route the collector through the public bank or expose the dashboard. Keep secrets in the respective service secret stores. Do not copy the bank environment to the laptop or collector.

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

Use independent, randomly generated URL-safe tokens, each with at least 32 random bytes (43–128 unpadded characters). Use a dedicated collector and new keys per environment. No URLs may include credentials, paths, query strings or fragments. The collector and bank must have different origins. Clocks must be synchronized.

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
