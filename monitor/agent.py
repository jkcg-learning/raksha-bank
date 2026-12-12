"""Schedule independent read-only probes and a bounded guest evaluation."""

import asyncio
import math
import sys
import time
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .observe import read_summary
from .probes import CASES, HEALTH, HINTS, HOME, probe
from .security import detections

STATIC = Path(__file__).parent / "static"
CHAT_INTERVAL = 300
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
CLOUD_HINTS = {
    "connecting": "Waiting for the first private cloud snapshot.",
    "offline": "Cloud observer offline. Check collector reachability and worker publication.",
    "unauthorized": "Collector rejected the reader. Check its private read credential.",
    "invalid": "Cloud snapshot rejected. Check the bank origin and collector version.",
    "stale": "Cloud snapshot expired or clocks disagree. Check worker time and connectivity.",
    "partial": "Only some workers are reporting. Totals and alerts may be incomplete.",
    "online": "Cloud coverage restored. All expected workers are reporting.",
}


class Agent:
    def __init__(
        self,
        target,
        *,
        demo=False,
        codex=False,
        interval=30,
        rounds=0,
        report=None,
        feed=None,
    ):
        local = urlsplit(target).hostname in LOCAL_HOSTS
        if feed is not None and (report is not None or demo or codex or rounds):
            raise ValueError("Cloud telemetry requires a separate read-only agent")
        if report and not local:
            raise ValueError("A local snapshot requires a loopback bank")
        self.environment = "local" if local and not feed else "cloud"
        self.feed = feed
        self.connection = "connecting"
        self.target = target
        self.demo = demo
        self.codex = codex
        self.interval = interval
        self.rounds = rounds
        self.report = report
        self.completed = 0
        self.in_round = False
        self.events = deque(maxlen=20)
        self.samples = {key: deque(maxlen=30) for key in (HOME, HEALTH, *CASES)}
        self.stopped = None
        self.active = set()

    def record(self, key, result):
        history = self.samples[key]
        previous = history[-1]["reason"] if history else None
        history.append(result)
        reason = result["reason"]
        if reason != previous:
            label = getattr(key, "name", key)
            event = {
                "name": label,
                "at": result["at"],
                "reason": reason,
                "hint": HINTS.get(reason, "Check recovered."),
            }
            self.events.appendleft(event)
            print(
                f"{label} · {reason or 'recovered'} · {event['hint']}",
                flush=True,
                file=sys.stderr,
            )

    async def services(self):
        for key, result in zip(
            (HOME, HEALTH),
            await asyncio.gather(probe(self.target, HOME), probe(self.target, HEALTH)),
            strict=True,
        ):
            self.record(key, result)

    async def chat(self):
        if self.stopped or self.completed >= self.rounds or self.in_round:
            return
        self.in_round = True
        try:
            for case in CASES:
                result = await probe(self.target, case, scripted=self.demo)
                self.record(case, result)
                if result["reason"] not in (None, "slow", "content"):
                    self.stopped = result["reason"]
                    break
            self.completed += 1
        finally:
            self.in_round = False

    async def watch_services(self):
        while True:
            await self.services()
            await asyncio.sleep(self.interval)

    async def watch_chat(self):
        while not self.stopped and self.completed < self.rounds:
            await self.chat()
            if self.completed < self.rounds and not self.stopped:
                await asyncio.sleep(CHAT_INTERVAL)

    async def watch_security(self):
        # Record transitions while the browser is closed, including short-lived alerts.
        while self.report or self.feed:
            start = time.monotonic()
            if self.feed:
                await self.feed.poll()
            self.snapshot()
            await asyncio.sleep(max(0.1, 5 - (time.monotonic() - start)))

    def snapshot(self):
        now = int(time.time())

        def row(key):
            rows = self.samples[key]
            name = getattr(key, "name", key)
            if not rows:
                return {"name": name, "state": "unmeasured"}
            last = rows[-1]
            reason = last["reason"]
            p95 = sorted(r["ms"] for r in rows)[math.ceil(len(rows) * 0.95) - 1]
            state = "warning" if reason == "slow" else "failed" if reason else "ok"
            age_limit = (
                self.interval * 2 + 10 if key in (HOME, HEALTH) else CHAT_INTERVAL + 240
            )
            if now - last["at"] > age_limit:
                state = "stale"
            return {
                "name": name,
                "state": state,
                **last,
                "p95": p95,
                "hint": HINTS.get(reason),
                "history": [{"ms": r["ms"], "bad": bool(r["reason"])} for r in rows],
            }

        services = [row(key) for key in (HOME, HEALTH)]
        chat = [row(key) for key in CASES]
        warnings = []
        if self.feed:
            link, telemetry = self.feed.snapshot()
            state = link["state"]
            if state != "online":
                warnings.append(CLOUD_HINTS[state])
            if state != self.connection:
                if (self.connection, state) != ("connecting", "online"):
                    self.events.appendleft(
                        {
                            "name": "Cloud connection",
                            "at": now,
                            "reason": None if state == "online" else state,
                            "hint": CLOUD_HINTS[state],
                        }
                    )
                self.connection = state
        else:
            telemetry = read_summary(self.report) if self.report else None
            link = {
                "state": "online" if telemetry else "offline" if self.report else "off",
                "last_seen": telemetry["at"] if telemetry else None,
                "expected": 1 if self.report else None,
                "workers": [],
            }
            if self.report and not telemetry:
                warnings.append(
                    "Local telemetry missing or over 20 seconds old. Check the observer process."
                )
        if telemetry:
            protection = telemetry.get("protection")
            if protection and (
                not protection["last_scan"] or now - protection["last_scan"] > 30
            ):
                warnings.append(
                    "Review scan is missing or stale. Check the API worker."
                )
            for key, label, deadline in (
                ("chat", "Chat", 60000),
                ("login", "Login", 10000),
                ("web_confirm", "Web confirmation", 10000),
            ):
                stats = telemetry[key]
                if stats["errors"]:
                    warnings.append(
                        f"{label} returned server errors in the last five minutes."
                    )
                if (stats["p95"] or 0) >= deadline * 0.8:
                    warnings.append(
                        f"{label} p95 is at or above 80% of the response deadline."
                    )
            usage = telemetry["usage"]
            if (
                usage
                and usage["limit_eur"] is not None
                and usage["reserved_eur"] >= usage["limit_eur"] * 0.8
            ):
                warnings.append(
                    "Model reservations reached 80% of the configured allowance."
                )
        checks = detections(telemetry)
        if link["state"] == "partial":
            for check in checks:
                if check["state"] == "ok":
                    check["state"] = "partial"
        if telemetry and telemetry.get("security") is None:
            warnings.append(
                "Security signals unavailable. Verify the observer version and restart it."
            )
        if telemetry and telemetry.get("security"):
            if telemetry["security"]["capped"]:
                warnings.append(
                    "High traffic. Security totals cover at most 5,000 requests per worker."
                )
            for check in checks:
                key = check["id"]
                if check["state"] in ("failed", "warning"):
                    warnings.append(check["name"])
                    if key not in self.active:
                        self.active.add(key)
                        self.events.appendleft(
                            {
                                "name": check["name"],
                                "at": now,
                                "reason": "security",
                                "hint": check["action"],
                            }
                        )
                elif (
                    key in self.active
                    and check["state"] == "ok"
                    and link["state"] == "online"
                ):
                    self.active.remove(key)
                    self.events.appendleft(
                        {
                            "name": check["name"],
                            "at": now,
                            "reason": None,
                            "hint": "Below threshold in the current window. Verify resolution privately.",
                        }
                    )
        return {
            "link": link,
            "target": self.target,
            "environment": self.environment,
            "security": checks,
            "at": now,
            "demo": self.demo,
            "codex": self.codex,
            "interval": self.interval,
            "services": services,
            "chat": chat,
            "telemetry": telemetry,
            "observing": bool(self.report or self.feed),
            "warnings": warnings,
            "events": list(self.events),
            "rounds": self.rounds,
            "completed": self.completed,
            "evaluating": self.in_round,
            "stopped": self.stopped,
        }


def dashboard(agent, cloud=None):
    sources = {agent.environment: agent}
    if cloud:
        if agent.environment != "local" or cloud.environment != "cloud":
            raise ValueError("Expected distinct local and cloud targets")
        sources["cloud"] = cloud

    @asynccontextmanager
    async def lifespan(_app):
        tasks = [
            asyncio.create_task(watch())
            for source in sources.values()
            for watch in (
                source.watch_services,
                source.watch_chat,
                source.watch_security,
            )
        ]
        try:
            yield
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    app = FastAPI(lifespan=lifespan, openapi_url=None, docs_url=None, redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    @app.middleware("http")
    async def private(request, call_next):
        response = await call_next(request)
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            }
        )
        return response

    @app.get("/status")
    async def status(environment: str = ""):
        source = sources.get(environment) if environment else agent
        if source is None:
            raise HTTPException(404, "Environment is not configured")
        data = source.snapshot()
        data["environments"] = list(sources)
        if cloud and source is not cloud:
            data["cloud_state"] = cloud.feed.state() if cloud.feed else "off"
        return data

    @app.get("/")
    async def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/screen.css")
    async def css():
        return FileResponse(STATIC / "screen.css")

    @app.get("/screen.js")
    async def js():
        return FileResponse(STATIC / "screen.js")

    return app
