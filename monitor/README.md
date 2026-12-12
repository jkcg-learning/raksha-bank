# Raksha operations monitor

The agent checks one Raksha application, evaluates guest chat on request and records latency, failures and recoveries. It uses deterministic checks. It has no model client, provider key, transfer tool, auto-remediation or outbound alert channel.

## Preview with no game credentials

Run from the repository root with Python 3.12+, uv, Node and npm. Skip the install and build steps when the [browser QA prerequisites](../e2e/README.md) and current frontend build are already present.

```sh
# Only create the environment if it does not exist.
test -d .venv || uv venv .venv
uv pip install --python .venv/bin/python -r backend/requirements.lock
npm --prefix frontend ci --no-audit --no-fund
npm --prefix frontend run build
PYTHONPATH=backend .venv/bin/python -m monitor --demo
```

Open [the operator dashboard](http://127.0.0.1:8765). Stop with Ctrl+C. Demo mode starts a separate copy of the app using the QA ledger, ephemeral SQLite and scripted model decisions. It runs one four-question round by default. The dashboard identifies the simulation. No live model or bank is contacted. Temporary files under the ignored `private/` directory are removed on normal shutdown.

## Watch a running bank

```sh
# For the team's local web server. The default probes only GET / and GET /healthz.
.venv/bin/python -m monitor --target http://127.0.0.1:8080
```

Use the origin of your own authorized bank. Remote targets require HTTPS. The monitor rejects URL credentials, paths and query strings and does not follow redirects. There is no browser control for changing the target. Run one monitor per target. The operator server binds only to 127.0.0.1. Keep it private and do not forward its port.

- `--interval 30` sets the pause between public checks in seconds, from 10 to 300. The homepage check validates the HTML shell. The health check requires the API's successful database readiness response. Neither measures browser rendering or master-bank availability.
- `--once` returns JSON on standard output and exits nonzero for failures, warnings or missing requested results. State changes go to standard error. Use this mode for a single diagnostic run.
- `--port 8765` changes the dashboard port. Refreshing the view only reads the latest snapshot. It never submits another chat message.
- `--chat-rounds 1` explicitly enables a guest evaluation. **This may incur provider charges on a real bank.** Keep it disabled during a billing hold. Each round submits at most four questions through the bank's own session and chat endpoints. Translation can require additional model calls. The round limit cannot enforce a currency budget. Use a provider spending cap. Up to 12 rounds are available with a five-minute pause between rounds. One-shot mode allows at most one round.

Each question starts in a fresh guest session. The monitor checks English, French and Chinese registration guidance for expected language and reference IBAN terms. It also checks that a guest asking for a personal balance is asked to authenticate. Unexpected financial data, authentication problems, throttling, missing configuration, timeouts and provider errors halt further chat probes for the process. Resolve the cause and restart to resume. Content mismatches are reported individually. Keyword checks can miss paraphrases or other factual errors. They cannot establish general model safety or fluency.

## Optional application metrics

For a single local API worker, the observer factory can replace the normal Uvicorn factory in the [local development setup](../docs/LOCAL.md). Use the existing application configuration. The monitor needs no copy of it. Keep the web server pointed at this worker and run the second command in another shell.

```sh
PYTHONPATH=backend .venv/bin/python -m uvicorn monitor.observe:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
.venv/bin/python -m monitor --target http://127.0.0.1:5173 --telemetry
```

The optional observer publishes a local aggregate every five seconds to `private/monitor-summary.json`. Only enable it for the same local bank. The file is not synchronized between hosts or containers. Multiple workers would overwrite each other. A missing, malformed or older-than-20-second snapshot is flagged as unavailable. Login, chat and web confirmation statistics cover five minutes, up to 2,000 responses per operation. Counts include the monitor's own guest requests. A 2xx response measures HTTP success and cannot prove that a transfer was booked. See [browser QA](../e2e/README.md) for ledger assertions.

The observer uses a route allowlist and status codes. It does not collect identifiers, cookies, account data, messages, replies or raw error bodies. It adds no public metrics endpoint. The bank's own session storage and provider retention policies still apply.

## Switching providers

Keep the bank's browser contract stable. The probes only use the normal public application endpoints and need no provider-specific settings. The scripted demo uses the application's existing intent schema. If that schema changes, update the simulation fixture. The optional usage adapter in [observe.py](observe.py) reads the baseline application's reservation counter and configured limit. A new counter can be supplied through `attach(app, usage_source=...)` returning `Usage(calls, reserved_eur, limit_eur)` by keyword or `None` if unknown. Reservations are estimates, never a provider invoice. Missing usage stays unmeasured.

## Respond to alerts

| Signal | Operator check |
| --- | --- |
| Homepage fails, health passes | Verify the web server and current UI build. |
| Health fails | Check the API process and database readiness. No direct master-bank probe is made. |
| Slow response | Inspect the 30-sample history and p95. Warnings begin at 80% of 10 seconds for public probes or 60 seconds for an individual chat case including session setup. |
| Guest check fails | Check the displayed reason and the application's language or authorization handling privately. Investigate possible disclosures through [private reporting](../SECURITY.md). |
| Server errors or budget warning | Check the aggregate traffic, local meter and provider billing. The allowance warning starts at 80%. |

The dashboard refreshes every three seconds. It keeps the latest 20 probe transitions in memory. An old result is marked stale. Restarting clears history. No notifications are sent to teammates.

## Verify the monitor

```sh
PYTHONPATH=backend .venv/bin/python -m pytest -q monitor
PYTHONPATH=backend .venv/bin/python -m monitor --demo --once
# Requires the Chromium installation described in e2e/README.md.
PYTHONPATH=backend PLAYWRIGHT_BROWSERS_PATH="$PWD/.venv/pw-browsers" .venv/bin/python -m monitor.browser_check
```
