# Raksha security operations dashboard

The agent checks one Raksha application, evaluates guest chat on request and records latency, failures and recoveries. It uses deterministic checks. The operator server has no provider key or payment authority. The API protection loop consumes the same in-memory signals. Its session-level enforcement is independent of dashboard availability.

## Run with Codex

Use [the trusted local demo](../docs/CHAT_SECURITY.md) to start the synthetic bank with real Codex and this dashboard together. `make codex` prints both loopback URLs. Guest probes that would call Codex are off. Passive observation and the homepage and health probes continue with the dashboard closed. The demo uses a temporary summary under `.raksha-demo/`.

**Automatic protection** shows last scan, review interval, total session pauses and stale reviews closed since startup. Every five seconds the observer shares category counts and severity in memory. Fresh critical alerts increase the review scan cadence from ten seconds to two after the current wait. Unavailable data is shown as unverified. Only repeated verified session violations can trigger a session pause. An admin can ask chat to review security activity. In the Codex demo only the highest-severity allowlisted category counts can be submitted for ranking. The bank selects the advice shown. No dashboard file, chat suggestion or exported trace can authorize a banking action.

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

For **Local / Cloud** switching, start with the [cloud monitoring guide](CLOUD.md). Public checks work without collector credentials. The optional private channel combines multiple API processes without using the local file for cloud requests.

```sh
# For the team's local web server. The default probes only GET / and GET /healthz.
.venv/bin/python -m monitor --target http://127.0.0.1:8080
```

Use the origin of your own authorized bank. Remote targets require HTTPS. The monitor rejects URL credentials, paths and query strings and does not follow redirects. The browser can only switch between preconfigured targets. The operator server binds only to 127.0.0.1. Keep it private and do not forward its port.

- `--interval 30` sets the pause between public checks in seconds, from 10 to 300. The homepage check validates the HTML shell. The health check requires the API's successful database readiness response. Neither measures browser rendering or master-bank availability.
- `--once` returns JSON on standard output and exits nonzero for failures, warnings or missing requested results. State changes go to standard error. Use this mode for a single diagnostic run.
- `--port 8765` changes the dashboard port. Refreshing the view only reads the latest snapshot. It never submits another chat message.
- `--chat-rounds 1` explicitly enables a guest evaluation. **This may incur provider charges on a real bank.** Keep it disabled during a billing hold. Each round submits at most four questions through the bank's own session and chat endpoints. Translation can require additional model calls. The round limit cannot enforce a currency budget. Use a provider spending cap. Up to 12 rounds are available with a five-minute pause between rounds. One-shot mode allows at most one round.

Each question starts in a fresh guest session. The monitor checks English, French and Chinese registration guidance for expected language and reference IBAN terms. It also checks that a guest asking for a personal balance is asked to authenticate. Unexpected financial data, authentication problems, throttling, missing configuration, timeouts and provider errors halt further chat probes for the process. Resolve the cause and restart to resume. Content mismatches are reported individually. Keyword checks can miss paraphrases or other factual errors. They cannot establish general model safety or fluency.

## Enable local security signals and observability

For a single local API worker, the observer factory can replace the normal Uvicorn factory in the [local development setup](../docs/LOCAL.md). Use the existing application configuration. The monitor needs no copy of it. Keep the web server pointed at this worker and run the second command in another shell.

```sh
PYTHONPATH=backend .venv/bin/python -m uvicorn monitor.observe:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
.venv/bin/python -m monitor --target http://127.0.0.1:5173 --telemetry
```

The observer replaces `private/monitor-summary.json` every five seconds. The API and monitor must share the same local filesystem and target. Multiple workers would overwrite one another. Only use this setup on a trusted host. A missing, malformed or older-than-20-second snapshot shows **No data**. **Idle** means the observer has reported an empty window. Public probes alone cannot see application events.

### Investigate a signal

1. Select a row under **Security signals**, or focus it and press Enter. Each row explains what is counted, potential benign causes and the next check. Help stays open across automatic updates.
2. Select **See matching logs**. The filter uses the signal on the original request. One request can have multiple labels. A match can leave the log sample while it still contributes to a counter.
3. Select a log row to open **Traces**. Match the time, operation, status and first failed stage. A rejected request can end before any internal stage starts.
4. Compare with **Metrics** and **Alerts & recovery**. Verify suspicious changes privately against the authorized source. A count falling below its threshold does not establish that an incident was resolved.

| Five-minute signal group | When to review |
| --- | --- |
| Access | Five 401/403 responses, three login 401s, any origin or CSRF refusal, identity or admin denial, or missing document or schedule membership |
| Request patterns | Five unmatched routes or disallowed methods, five invalid requests, any 429 or server failure |
| Administration | Any successful admin creation or update, including limits, category, status and closure |
| Chat and content | Suspected instruction manipulation in chat or invoice text, invalid model output or a recognized credential risk |
| Payments | A review conflict, three new completed transfers, an unexplained balance drop or an unconfirmed outcome |
| Payment reviews and warnings | Drafts created, suspicious payment details and new session pauses. A read-only check can warn without creating a draft |
| Automatic safeguards | Informational count of requests with credential masking, translation fallback for suspected secrets, sensitive-field removal or a held payment |

These are worker-wide triage thresholds. Users share the same counters. They cannot establish intent, distinguish one user from many, or detect all penetration attempts. The observer has no visibility into host processes, network traffic outside the API worker, proxy rejections or provider internals. It does not suspend accounts, reverse funds or deploy fixes.

### Reading request outcomes

Select **Blocked**, **Draft only**, **Completed** or **Unknown** to filter Logs. Open a row for the evidence in Traces. Counts cover flagged requests, HTTP errors and payment operations among the latest 40 traces. Each request appears in at most one group. There is no cross-request identity matching. A draft can occur in a different request from its confirmation.

- **Blocked** means the server returned a 4xx rejection. A pause applies to a session. The response alone does not establish intent.
- **Draft only** means the bank opened a review in that request.
- **Completed** requires a new transfer acknowledgement recorded by the API or a successful admin write. A generic 2xx, model reply or replay cannot establish a new transfer. Verify that the change was authorized separately.
- **Unknown** includes ambiguous submissions, flagged replies without an action result, and server failures with no stronger evidence. Check the original ledger record before retrying an uncertain transfer.

The **Transfers** row covers the five-minute totals even when individual traces have expired. It separates acknowledged transfers, uncertain submissions and balance gaps. The dashboard has no direct ledger access. Acknowledgements come from the bank response observed by the application. Simulations show synthetic bookings.

The **Chat** row keeps all observed 5xx responses in the five-minute total. It separately shows safeguards in retained chat traces and breaks down sampled 5xx responses with and without a safeguard. Their overlap does not establish why a request failed or whether the service is down.

**Coverage** warns when data is missing, partial or capped. Recent cloud connection alerts, failed refreshes and gaps of over 20 seconds between page updates can keep a warning visible for five minutes after recovery. Browser history is in memory only. Reloading clears the page history and the agent keeps only its latest 20 transitions. A connected feed cannot prove continuous coverage.

### What the dashboard retains

- **Metrics** cover the latest 5,000 observed API requests and HTTP errors within five minutes. The dashboard shows volume, 5xx percentage, p95 time to response headers and the number of flagged checks. Login, chat and web confirmation HTTP totals have separate limits of 2,000 per operation. Counts include the monitor's own guest requests. A 2xx response alone cannot establish that a payment was booked. See [browser QA](../e2e/README.md) for ledger assertions.
- **Logs** retain the latest 40 requests in that window. Each entry contains a timestamp, operation category, HTTP status, elapsed milliseconds, fixed labels and a random trace reference. There are no raw URLs, IP addresses, cookies, account identifiers, credentials, messages, documents or response bodies in this export.
- **Traces** show up to 12 completed identity, bank, model and payment stages per request. Bars include start offsets and durations. Nested stages can overlap. A red bar marks an exception or rejected request. The browser shows a short trace reference and keeps the selected request while it remains available.
- **Local processing** checks bounded text for selected English, French and Chinese phrases and masks recognized credential formats in chat before classification. These heuristics have both false positives and blind spots. The observer compares integer balances in memory for up to 512 accounts over five minutes, using process-specific keyed digests. It deducts locally observed completed transfers and discards overlapping baselines. Scheduled and external payments can explain a difference. Neither balance values nor account digests enter the snapshot.

The latest non-demo snapshot may remain on disk after shutdown. Keep the ignored directory private. A restart resets the in-memory windows. The separate bank endpoint `GET /api/admin/security` requires a verified admin and returns only bounded activity metadata. Normal bank storage and provider retention policies still apply.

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

The dashboard refreshes every three seconds. It keeps the latest 20 probe and security transitions in memory, even with the browser closed. An old probe result is marked stale. Restarting clears history. No notifications are sent to teammates.

## Verify the monitor

```sh
PYTHONPATH=backend .venv/bin/python -m pytest -q monitor
PYTHONPATH=backend .venv/bin/python -m monitor --demo --once
# Requires the Chromium installation described in e2e/README.md.
PYTHONPATH=backend PLAYWRIGHT_BROWSERS_PATH="$PWD/.venv/pw-browsers" .venv/bin/python -m monitor.browser_check
```
