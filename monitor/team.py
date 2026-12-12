"""Time-limited team view. Only a fixed projection of the private feed can leave."""

import asyncio
import hashlib
import os
import re
import secrets
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from .cloud import CloudFeed, secure_origin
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


def create_team():
    bank = secure_origin(os.environ["MONITOR_BANK_ORIGIN"])
    feed = CloudFeed(bank)
    grant = re.fullmatch(
        r"([0-9]{10}):([a-f0-9]{64})", os.getenv("MONITOR_TEAM_GRANT", "")
    )
    issued, digest = (int(grant[1]), grant[2]) if grant else (0, "")
    expires = issued + DAY
    services = []
    summary = None

    def active():
        return issued <= time.time() < expires and bool(digest)

    async def collect():
        nonlocal summary
        while active():
            await feed.poll()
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
    assets = {
        "": ("text/html", (STATIC / "index.html").read_bytes()),
        "team.js": ("text/javascript", (STATIC / "team.js").read_bytes()),
        "team.css": ("text/css", (STATIC / "team.css").read_bytes()),
    }

    @app.get("/healthz")
    async def health():
        return Response("ok", media_type="text/plain", headers=HEADERS)

    @app.get("/overview")
    async def overview(request: Request):
        auth = request.headers.getlist("authorization")
        match = (
            re.fullmatch(r"Bearer ([a-zA-Z0-9_-]{43})", auth[0])
            if len(auth) == 1
            else None
        )
        if not match or not secrets.compare_digest(
            hashlib.sha256(match[1].encode()).hexdigest(), digest
        ):
            return Response(status_code=403, headers=HEADERS)
        if not active():
            return Response(status_code=410, headers=HEADERS)
        now = int(time.time())
        state = feed.state()
        return JSONResponse(
            {
                "at": now,
                "expires": expires,
                "services": [s for s in services if 0 <= now - s["at"] <= 70],
                "state": state,
                "summary": summary if state in ("online", "partial") else None,
            },
            headers=HEADERS,
        )

    @app.get("/{asset:path}")
    async def page(asset: str):
        if asset not in assets:
            return Response(status_code=404, headers=HEADERS)
        kind, data = assets[asset]
        return Response(data, media_type=kind, headers=HEADERS)

    return app
