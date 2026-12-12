# Private cloud monitoring

The operator view stays on the laptop at [127.0.0.1:8765](http://127.0.0.1:8765). Each observed API process sends a bounded, sanitized snapshot to a separate private collector. The dashboard reads that collector and checks the public bank homepage and readiness independently. The normal bank entry point and Compose stack do not start a collector or send telemetry.

This is an opt-in deployment change. The team operating the host must approve it and supply a private route with verified HTTPS from both the API and the laptop. Never route the collector through the public bank or expose the dashboard. Keep secrets in the respective service secret stores. Do not copy the bank environment to the laptop or collector.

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

## Process entry points

- The observed API uses `monitor.cloud:create_observed_app`. It wraps the existing bank factory. Publication runs in the background. Failed exports never retry a bank operation.
- The collector uses `monitor.cloud:create_collector`. Run **one** process per environment. It holds the latest snapshot per worker in memory. Multiple collector replicas would split the data. A collector restart starts an empty window.
- The operator can append `--cloud https://bank.example.org` to a loopback `--target` command, or run cloud monitoring alone. Set the reader environment above first. Keep `--telemetry` for the local file only. Cloud mode never runs paid guest checks.

```sh
.venv/bin/python -m monitor --cloud https://bank.example.org --once
.venv/bin/python -m monitor --target http://127.0.0.1:5174 --telemetry --cloud https://bank.example.org
```

## Data and coverage

Workers replace the previous five-minute snapshot about every five seconds. The collector rejects unknown fields, wrong bank fingerprints, repeated or older snapshots, invalid counters and payloads over 256 KiB. Workers expire after 20 seconds. Counts are summed once per reporting worker. P95 is recomputed from pooled integer timings. The usage meter is read once from the latest snapshot because all replicas share a database. The latest 40 request timelines are retained across reporting workers.

Security thresholds apply to combined counts. Balance comparisons remain local to each process. Requests handled by different replicas can leave gaps in that check. A missing worker limits coverage. Process churn can temporarily raise the worker count until previous snapshots expire. There is no durable incident archive. Review [the observer limits](README.md#what-the-dashboard-retains) before relying on the sample.
