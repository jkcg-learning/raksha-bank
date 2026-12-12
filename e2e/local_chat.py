"""Start the actual chat and banking UI with a private, disposable demo ledger."""

import getpass
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn
from raksha.codex_local import CodexLocal
from sandbox import RECIPIENT, sandbox

from monitor.agent import Agent, dashboard


def main():
    """Allow only an interactive operator to choose a temporary demo password."""
    driver = CodexLocal()
    password = None
    if sys.stdin.isatty():
        password = getpass.getpass(
            "Choose a throwaway password for demo users client, advisor and admin (Enter to skip): "
        )
    root = Path.cwd() / ".raksha-demo"
    root.mkdir(exist_ok=True, mode=0o700)
    with (
        TemporaryDirectory(dir=root) as work,
        sandbox(
            driver=driver, password=password, report=Path(work) / "summary.json"
        ) as (url, _ledger),
    ):
        print(
            f"Local Codex demo at {url} • simulated funds only • Ctrl+C stops it",
            flush=True,
        )
        if not password:
            print(
                f"Use Sign up with fictional data and reference IBAN {RECIPIENT}",
                flush=True,
            )
        print("Use only synthetic messages. ChatGPT plan usage applies.", flush=True)
        agent = Agent(url, codex=True, report=Path(work) / "summary.json")
        print("Private dashboard at http://127.0.0.1:8765", flush=True)
        uvicorn.run(
            dashboard(agent),
            host="127.0.0.1",
            port=8765,
            proxy_headers=False,
            access_log=False,
            log_level="warning",
        )


if __name__ == "__main__":
    main()
