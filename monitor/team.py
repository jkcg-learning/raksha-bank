"""Separate time-limited grants for the summary and sanitized operations views."""

import asyncio
import hashlib
import hmac
import os
import re
import secrets
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from .cloud import CloudFeed, secure_origin
from .engine import Agent
from .probes import HEALTH, HOME, probe
from .security import detections

DAY = 86400
STATIC = Path(__file__).with_name("team_static")
HEADERS = {
    "Cache-Control": "private, no-store",
    "Referrer-Policy": "no-referrer",
    "X-Robots-Tag": "noindex, nofollow, noarchive",
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
        "img-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    ),
}


def project_view(view, partial):
    """Keep the original report, sample rows and identifiers on the server."""
    report = view.report
    stats = report.security
    signals = detections({"security": {"counts": stats.counts}})
    if partial:
        for item in signals:
            if item["state"] == "ok":
                item["state"] = "partial"
    return {
        "at": report.at,
        "reporting": len(view.workers),
        "expected": view.expected,
        "requests": stats.requests,
        "errors": stats.failures,
        "p95": stats.p95,
        "capped": stats.capped,
        "signals": [
            {k: item[k] for k in ("id", "name", "state", "count", "description")}
            for item in signals
        ],
        "traffic": {
            key: getattr(report, key).model_dump(
                include={"accepted", "rejected", "errors", "p95"}
            )
            for key in ("login", "chat", "web_confirm")
        },
    }


class Grant:
    def __init__(self, variable):
        match = re.fullmatch(r"([0-9]{10}):([a-f0-9]{64})", os.getenv(variable, ""))
        self.issued, self.digest = (int(match[1]), match[2]) if match else (0, "")
        self.expires = self.issued + DAY

    def active(self):
        return bool(self.digest) and self.issued <= time.time() < self.expires

    def denial(self, request):
        auth = request.headers.getlist("authorization")
        match = (
            re.fullmatch(r"Bearer ([a-zA-Z0-9_-]{43})", auth[0])
            if len(auth) == 1
            else None
        )
        if not match or not secrets.compare_digest(
            hashlib.sha256(match[1].encode()).hexdigest(), self.digest
        ):
            return Response(status_code=403, headers=HEADERS)
        if not self.active():
            return Response(status_code=410, headers=HEADERS)
        return None


class SharedFeed:
    """Use only the collector's validated, bounded types. Never pass through raw IDs."""

    def __init__(self, feed):
        self.feed = feed
        self.salt = secrets.token_bytes(32)

    def alias(self, kind, value):
        return hmac.digest(self.salt, (kind + value).encode(), "sha256").hex()[:16]

    def snapshot(self):
        link, report = self.feed.snapshot()
        workers = [
            {
                "worker": self.alias("worker", w["worker"]),
                **{k: w[k] for k in ("at", "requests", "failures")},
            }
            for w in link["workers"]
        ]
        link = {
            **{k: link[k] for k in ("state", "expected", "last_seen")},
            "workers": workers,
        }
        if report is None:
            return link, None
        stats = report["security"]
        data = {"at": report["at"]}
        for key in ("login", "chat", "web_confirm"):
            data[key] = {
                k: report[key][k] for k in ("accepted", "rejected", "errors", "p95")
            }
        for key, fields in (
            ("usage", ("calls", "reserved_eur", "limit_eur")),
            (
                "protection",
                (
                    "last_scan",
                    "assessed",
                    "interval",
                    "holds",
                    "closed_reviews",
                    "pauses_enabled",
                ),
            ),
        ):
            data[key] = {k: report[key][k] for k in fields} if report.get(key) else None
        data["security"] = {
            **{
                k: stats[k] for k in ("requests", "failures", "p95", "counts", "capped")
            },
            "entries": [
                {
                    "trace": self.alias("trace", e["trace"]),
                    **{k: e[k] for k in ("at", "operation", "status", "ms", "flags")},
                    "spans": [
                        {k: s[k] for k in ("name", "start", "ms", "ok")}
                        for s in e["spans"][:12]
                    ],
                }
                for e in stats["entries"][:40]
            ],
        }
        return link, data


def create_team():
    bank = secure_origin(os.environ["MONITOR_BANK_ORIGIN"])
    feed = CloudFeed(bank)
    aggregate = Grant("MONITOR_TEAM_GRANT")
    operations = Grant("MONITOR_OPERATIONS_GRANT")
    if operations.digest == aggregate.digest:
        operations.digest = ""
    agent = Agent(bank, feed=SharedFeed(feed))
    services = []
    summary = None

    def active():
        return aggregate.active() or operations.active()

    async def collect():
        nonlocal summary
        while active():
            await feed.poll()
            if operations.active():
                agent.snapshot()  # Collect alert transitions even with no open browser.
            state = feed.state()
            summary = (
                project_view(feed.view, state == "partial")
                if state in ("online", "partial")
                else None
            )
            await asyncio.sleep(5)

    async def check_bank():
        while active():
            results = await asyncio.gather(probe(bank, HOME), probe(bank, HEALTH))
            services.clear()
            for name, result in zip((HOME, HEALTH), results, strict=True):
                agent.record(name, result)
                services.append(
                    {
                        "name": name,
                        "at": result["at"],
                        "ms": result["ms"],
                        "ok": result["reason"] is None,
                    }
                )
            await asyncio.sleep(30)

    @asynccontextmanager
    async def lifespan(_app):
        tasks = [asyncio.create_task(fn()) for fn in (collect, check_bank)]
        try:
            yield
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    app = FastAPI(lifespan=lifespan, openapi_url=None, docs_url=None, redoc_url=None)
    screen = STATIC.with_name("static")
    assets = {
        "operations": ("text/html", (screen / "index.html").read_bytes()),
        "screen.js": ("text/javascript", (screen / "screen.js").read_bytes()),
        "screen.css": ("text/css", (screen / "screen.css").read_bytes()),
        "": ("text/html", (STATIC / "index.html").read_bytes()),
        "team.js": ("text/javascript", (STATIC / "team.js").read_bytes()),
        "team.css": ("text/css", (STATIC / "team.css").read_bytes()),
    }

    @app.get("/healthz")
    async def health():
        return Response("ok", media_type="text/plain", headers=HEADERS)

    @app.get("/overview")
    async def overview(request: Request):
        if denial := aggregate.denial(request):
            return denial
        now = int(time.time())
        state = feed.state()
        return JSONResponse(
            {
                "at": now,
                "expires": aggregate.expires,
                "services": [s for s in services if 0 <= now - s["at"] <= 70],
                "state": state,
                "summary": summary if state in ("online", "partial") else None,
            },
            headers=HEADERS,
        )

    @app.get("/activity")
    async def activity(request: Request):
        if denial := operations.denial(request):
            return denial
        data = agent.snapshot()
        data.update(environments=["cloud"], expires=operations.expires)
        return JSONResponse(data, headers=HEADERS)

    @app.get("/{asset:path}")
    async def page(asset: str):
        if asset not in assets:
            return Response(status_code=404, headers=HEADERS)
        kind, data = assets[asset]
        return Response(data, media_type=kind, headers=HEADERS)

    return app
