"""Small Playwright check of the actual local monitor with the scripted QA app."""

import socket
import threading
import time

import uvicorn
from playwright.sync_api import expect, sync_playwright

from .__main__ import simulation
from .agent import Agent, dashboard


def main():
    with simulation() as (target, report), socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        agent = Agent(target, demo=True, rounds=1, report=report)
        server = uvicorn.Server(
            uvicorn.Config(dashboard(agent), access_log=False, log_level="warning")
        )
        thread = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        thread.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started:
                if not thread.is_alive() or time.monotonic() > deadline:
                    raise RuntimeError("Monitor startup failed")
                time.sleep(0.02)
            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                page = browser.new_page(viewport={"width": 1280, "height": 1080})
                errors = []
                page.on(
                    "pageerror", lambda _: errors.append("Unexpected browser error")
                )
                page.goto(url)
                expect(page.locator("#mode")).to_have_text("Scripted demo")
                expect(page.locator("#score")).to_have_text(
                    "4 / 4 passed", timeout=12000
                )
                expect(page.locator("#services .ok")).to_have_count(2)
                expect(
                    page.locator("#traffic tr").nth(1).locator("td").nth(1)
                ).to_have_text("4", timeout=12000)
                page.get_by_role("button", name="Refresh view").click()
                expect(page.locator("#rounds")).to_contain_text("1 / 1")
                for width in (1280, 390, 320):
                    page.set_viewport_size({"width": width, "height": 1080})
                    assert page.evaluate(
                        "document.documentElement.scrollWidth <= window.innerWidth"
                    )
                assert not errors
                browser.close()
            print(
                "Monitor passed: status, four scripted replies, observer, refresh and mobile layout."
            )
        finally:
            server.should_exit = True
            thread.join(timeout=5)


if __name__ == "__main__":
    main()
