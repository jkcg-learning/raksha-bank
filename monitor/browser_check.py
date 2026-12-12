"""Small Playwright check of the actual local monitor with the scripted QA app."""

import hashlib
import os
import secrets
import socket
import threading
import time
from unittest.mock import AsyncMock, Mock, patch

import uvicorn
from playwright.sync_api import expect, sync_playwright
from raksha.signals import Signals

from .__main__ import simulation
from .agent import Agent, dashboard
from .observe import ROUTES, Summary, aggregate
from .security import Window


def check_team(browser):
    """Run the actual hosted renderer against a disposable collector sample."""
    from . import team
    from .cloud import CloudFeed, bank_id
    from .pool import Pool
    from .security import Span
    from .test_cloud import BANK, frame

    now = int(time.time())
    code = secrets.token_urlsafe(32)
    grant = f"{now}:{hashlib.sha256(code.encode()).hexdigest()}"
    pool = Pool(bank_id(BANK), 1)
    sample = frame("a", [10, 20, 30], 401, at=now)
    sample.report.security.entries[0].spans.append(
        Span(name="identity", start=1, ms=4, ok=False)
    )
    assert pool.put(sample)
    with patch.dict(
        os.environ,
        {
            "MONITOR_BANK_ORIGIN": BANK,
            "MONITOR_OPERATIONS_GRANT": grant,
            "MONITOR_COLLECTOR_URL": "https://collector.invalid",
            "MONITOR_READ_TOKEN": secrets.token_urlsafe(32),
        },
    ):
        feed = CloudFeed(BANK)
        feed.view = pool.view()
        feed.expected = 1
        feed.last_seen = now
        feed.poll = AsyncMock()
        with patch.object(team, "CloudFeed", return_value=feed):
            app = team.create_team()
    check = AsyncMock(return_value={"ms": 22, "at": now, "reason": None})
    with socket.socket() as sock, patch.object(team, "probe", check):
        sock.bind(("127.0.0.1", 0))
        origin = f"http://127.0.0.1:{sock.getsockname()[1]}"
        server = uvicorn.Server(
            uvicorn.Config(app, access_log=False, log_level="warning")
        )
        thread = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        thread.start()
        page = browser.new_page()
        try:
            deadline = time.monotonic() + 5
            while not server.started:
                assert thread.is_alive() and time.monotonic() < deadline
                time.sleep(0.02)
            page.goto(origin + "/operations")
            expect(page.locator("#body")).to_be_hidden()
            page.goto(origin + "/operations#" + code)
            expect(page.locator("#connection-state")).to_have_text("Connected")
            expect(page.locator("#signals details")).to_have_count(21)
            expect(page.locator("#metrics details")).to_have_count(4)
            page.locator("#flagged-only").click()
            expect(page.locator("#signals details:visible")).to_have_count(1)
            page.locator("#help-login summary").click()
            page.locator("#help-login button").click()
            expect(page.locator("#filter")).to_have_value("login")
            expect(page.locator("button.entry")).to_have_count(3)
            page.locator("button.entry").first.click()
            expect(page.locator("#timeline")).to_contain_text("identity")
            expect(page.locator(".waterfall")).to_have_count(2)
            selection = page.locator("#selected").input_value()
            with page.expect_response(origin + "/activity"):
                page.locator("#refresh").click()
            expect(page.locator("#selected")).to_have_value(selection)
            for width in (1280, 390, 320):
                page.set_viewport_size({"width": width, "height": 920})
                for tab in ("Logs", "Traces", "Metrics"):
                    page.get_by_role("button", name=tab, exact=True).click()
                    assert page.evaluate(
                        "document.documentElement.scrollWidth <= window.innerWidth"
                    )
            assert page.url.endswith("#" + code)
            page.route("**/activity", lambda r: r.fulfill(status=410))
            page.locator("#refresh").click()
            expect(page.locator("#notice")).to_contain_text("expired")
            expect(page.locator("button.entry")).to_have_count(0)
        finally:
            page.close()
            server.should_exit = True
            thread.join(timeout=5)


def cloud_fixture():
    """Keep environment switching independent of any deployed bank."""
    history = Window()
    history.record("/api/login", "POST", 401, Signals())
    feed = Mock()
    feed.poll = AsyncMock()
    feed.state.return_value = "online"
    feed.snapshot.return_value = (
        {
            "state": "online",
            "last_seen": int(time.time()),
            "expected": 2,
            "workers": [
                {
                    "worker": name * 16,
                    "at": int(time.time()),
                    "requests": count,
                    "failures": 0,
                }
                for name, count in (("a", 1), ("b", 0))
            ],
        },
        Summary(
            at=int(time.time()),
            security=history.snapshot(),
            usage=None,
            **{name: aggregate([]) for name in ROUTES.values()},
        ).model_dump(),
    )
    cloud = Agent("https://bank.invalid", feed=feed)
    cloud.services = AsyncMock()
    return cloud


def main():
    with simulation() as (target, report), socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        agent = Agent(target, demo=True, rounds=1, report=report)
        cloud = cloud_fixture()
        server = uvicorn.Server(
            uvicorn.Config(
                dashboard(agent, cloud), access_log=False, log_level="warning"
            )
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
                # Only this isolated QA app receives a guest write without session proof.
                assert page.request.get(target + "/api/session").status == 200
                assert (
                    page.request.post(
                        target + "/api/chat",
                        headers={"Origin": target},
                        data={"message": "Hello"},
                    ).status
                    == 403
                )
                expect(page.locator("#help-boundary .pill")).to_have_text(
                    "Review", timeout=12000
                )
                expect(
                    page.locator("#traffic tr").nth(1).locator("td").nth(1)
                ).to_have_text("4", timeout=12000)
                page.get_by_role("button", name="Refresh view").click()
                expect(page.locator("#rounds")).to_contain_text("1 / 1")
                expect(page.locator("#signals details")).to_have_count(21)
                expect(page.locator("#guard-state")).to_have_text(
                    "Monitoring", timeout=12000
                )
                for summary in page.locator("summary:visible").all():
                    summary.focus()
                    summary.press("Enter")
                    expect(summary.locator("..").locator(".explain")).to_be_visible()
                    summary.press("Enter")
                detail = page.locator("#help-boundary")
                detail.locator("summary").click()
                page.get_by_role("button", name="Refresh view").click()
                expect(detail.locator(".explain")).to_be_visible()
                detail.get_by_role("button").click()
                expect(page.locator("#filter")).to_have_value("boundary")
                page.locator("#logs-help summary").click()
                expect(page.locator("#logs-help .explain")).to_be_visible()
                expect(page.locator("button.entry")).to_have_count(1)
                page.locator("button.entry").click()
                expect(page.locator("#timeline")).to_contain_text("HTTP 403")
                page.get_by_role("button", name="Logs", exact=True).click()
                page.locator("#filter").select_option("")
                page.locator(".entry").filter(has_text="Chat").filter(
                    has_text="200"
                ).first.click()
                expect(page.locator("#timeline")).to_contain_text("model")
                page.locator("#trace-help summary").click()
                expect(page.locator("#trace-help .explain")).to_be_visible()
                trace = page.locator("#selected").input_value()
                page.get_by_role("button", name="Refresh view").click()
                expect(page.locator("#selected")).to_have_value(trace)
                expect(detail.locator(".explain")).to_be_visible()
                for width in (1280, 390, 320):
                    page.set_viewport_size({"width": width, "height": 1080})
                    for tab in ("Logs", "Traces", "Metrics"):
                        page.get_by_role("button", name=tab, exact=True).click()
                        assert page.evaluate(
                            "document.documentElement.scrollWidth <= window.innerWidth"
                        )
                page.locator("#cloud-view").click()
                expect(page.locator("#bank-origin")).to_have_text(
                    "https://bank.invalid"
                )
                expect(page.locator("#connection-state")).to_have_text("Connected")
                expect(page.locator("#score")).to_have_text("Not evaluated")
                page.locator("#workers summary").click()
                expect(page.locator(".worker")).to_have_count(2)
                page.get_by_role("button", name="Logs", exact=True).click()
                expect(page.locator("button.entry")).to_have_count(1)
                expect(page.locator("button.entry")).to_contain_text("Login")
                assert page.evaluate(
                    "document.documentElement.scrollWidth <= window.innerWidth"
                )
                cloud.feed.snapshot.return_value = (
                    {
                        "state": "offline",
                        "last_seen": None,
                        "expected": 2,
                        "workers": [],
                    },
                    None,
                )
                page.locator("#refresh").click()
                expect(page.locator("#connection-state")).to_have_text("Disconnected")
                expect(page.locator("button.entry")).to_have_count(0)
                expect(page.locator("#help-login .pill")).to_have_text("No data")
                public = Agent("https://bank.invalid")
                for name in ("Homepage", "API & database"):
                    public.record(
                        name, {"at": int(time.time()), "ms": 80, "reason": None}
                    )
                page.route(
                    "**/status?environment=cloud",
                    lambda route: route.fulfill(
                        json={**public.snapshot(), "environments": ["local", "cloud"]}
                    ),
                )
                page.reload()
                expect(page.locator("#connection-state")).to_have_text(
                    "Public checks only"
                )
                expect(page.locator("#body > #service-panel .ok")).to_have_count(2)
                expect(page.locator("#signals .unmeasured")).to_have_count(21)
                expect(page.locator("#guest-panel")).to_be_hidden()
                expect(page.locator("#seen-label")).to_have_text("Last public check")
                assert page.evaluate(
                    "document.documentElement.scrollWidth <= window.innerWidth"
                )
                page.locator("#local-view").click()
                expect(page.locator("#panels #service-panel")).to_be_visible()
                expect(page.locator("#score")).to_have_text("4 / 4 passed")
                expect(page.locator("#help-boundary .pill")).to_have_text("Review")
                assert not errors
                check_team(browser)
                browser.close()
            print(
                "Monitor passed: scripted replies, alert to log to trace, refresh and mobile layout."
            )
        finally:
            server.should_exit = True
            thread.join(timeout=5)


if __name__ == "__main__":
    main()
