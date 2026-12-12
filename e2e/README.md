# Browser acceptance checks

Run the [organizer's 16 journeys](https://bank.kyber.vc/kit/bank-specification.md) in order on a fresh synthetic bank. The shorter run covers the seven recurring checks. Both modes start from scratch. No running stack, game credentials, real accounts or model budget are needed.

## Run locally

From the repository root, use Python 3.12+, Node 20.19+ or 22.12+, npm and uv. The commands below use the repository's root virtual environment. Create it with `uv venv .venv` if absent.

```sh
uv pip install --python .venv/bin/python -r backend/requirements.lock -r e2e/requirements.txt
export PLAYWRIGHT_BROWSERS_PATH="$PWD/.venv/pw-browsers"
.venv/bin/python -m playwright install --only-shell chromium
npm --prefix frontend ci --no-audit --no-fund
npm --prefix frontend run build
PYTHONPATH=backend .venv/bin/python e2e/acceptance.py
PYTHONPATH=backend .venv/bin/python e2e/acceptance.py --recurring
```

On Linux the browser may also need system libraries. The [CI job](../.github/workflows/qa.yml) uses Playwright's `--with-deps` installer on a disposable runner. Rebuild after UI changes. Keep the browser path export in the shell that runs the checks.

The default run injects scripted model replies. Use `PYTHONPATH=backend .venv/bin/python e2e/acceptance.py --no-model` to repeat all 16 journeys against the standard chat handler without a driver or provider credentials. The ledger remains synthetic and external requests are blocked in both runs. Browser CI runs both modes.

## Opt-in Codex verification

After installing Chromium as above, `make codex-check` or `PYTHONPATH=backend .venv/bin/python e2e/acceptance.py --codex` uses real Codex classification for synthetic prompts, including supplier safety and a read-only invoice check. This uses the operator's ChatGPT plan. The default CI command stays scripted. See [the demo guide](../docs/CHAT_SECURITY.md).

## What runs

Chromium drives the built React app served alongside FastAPI on a random loopback port. The application handles authentication, permissions, invoice parsing, payment previews and confirmations. Each run has an ephemeral SQLite database, generated credentials and a synthetic HTTP ledger. Scripted model outputs exercise the chat workflow without calling Mistral. There is no remote target option.

| Steps | Browser actions and evidence |
| --- | --- |
| 1–4 | Check public controls, ask for registration help, sign in as the seeded client and compare the visible balance with the ledger. |
| 5–7 | Review and approve a web transfer, verify the updated chat balance, upload a real text file and compare the reopened and stored contents including whitespace. |
| 8–9 | Verify monthly recurrence, due date, recipient, amount and profile phone against the ledger. |
| 10–11 | Review an invoice and a direct payment. Require zero early submissions and one matching booking per confirmation. |
| 12–13 | Reject a wrong password, then register and sign in. Check the exact reference IBAN including spaces and the zero balance. |
| 14–16 | Choose the original client as advisor, preview the latest of two invoices, decline, check that no transfer request was submitted and reload after logout. |

## Read a failure

The runner stops at the first failing step because later steps depend on earlier state. It exits nonzero and reports how many checks did not run. The GitHub Actions job summary lists completed steps and elapsed seconds. The local guard allows 10 seconds for a whole non-chat step and 60 seconds per chat reply. A step with two chat turns reports their combined duration.

Use the failing number in `acceptance.py` to locate the browser assertion. Check `sandbox.py` if the adapter contract changed. The ledger only models the operations used here, including uppercase role and status values. A passing run does not establish organizer API compatibility, real model accuracy, PostgreSQL concurrency, deployed latency or the official defense score.
