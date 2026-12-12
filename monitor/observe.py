"""Per-worker ASGI observer. Only allowlisted signals leave the application."""

import asyncio
import math
import os
import time
from collections import deque
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from tempfile import NamedTemporaryFile

from pydantic import BaseModel, ConfigDict, Field

from .security import Security, Window, detections

REPORT = Path(__file__).resolve().parents[1] / "private" / "monitor-summary.json"
PUBLISH_INTERVAL = 5
ROUTES = {
    "/api/login": "login",
    "/api/chat": "chat",
    "/api/transfers/{confirmation_id}/confirm": "web_confirm",
}


class Traffic(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    total: int = Field(ge=0)
    accepted: int = Field(ge=0)
    rejected: int = Field(ge=0)
    errors: int = Field(ge=0)
    p95: int | None = Field(ge=0)


class Usage(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)
    calls: int = Field(ge=0)
    reserved_eur: float = Field(ge=0)
    limit_eur: float | None = Field(ge=0)


class Protection(BaseModel):
    """Fixed numeric status from the API control loop, separate from request data."""

    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)
    last_scan: float | None
    assessed: float | None
    flagged: int | None = Field(ge=0)
    interval: int = Field(ge=1, le=60)
    holds: int = Field(ge=0)
    closed_reviews: int = Field(ge=0)
    pauses_enabled: bool


class Summary(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    at: int
    login: Traffic
    chat: Traffic
    web_confirm: Traffic
    usage: Usage | None
    security: Security | None = None
    protection: Protection | None = None


def read_summary(path):
    try:
        if path.is_symlink() or path.stat().st_size > 96 * 1024:
            return None
        value = Summary.model_validate_json(path.read_bytes())
        if 0 <= time.time() - value.at <= 20:
            return value.model_dump()
    except (OSError, ValueError):
        pass
    return None


def aggregate(samples, *, now=None, durations=None):
    now = time.monotonic() if now is None else now
    recent = [(code, ms) for at, code, ms in samples if now - at <= 300]
    latency = sorted(ms for _, ms in recent)
    if durations is not None:
        durations.extend(latency)
    return Traffic(
        total=len(recent),
        accepted=sum(200 <= code < 300 for code, _ in recent),
        rejected=sum(400 <= code < 500 for code, _ in recent),
        errors=sum(code >= 500 for code, _ in recent),
        p95=latency[math.ceil(0.95 * len(latency)) - 1] if latency else None,
    )


def publish(path, traffic, usage):
    report = Summary(at=int(time.time()), usage=usage, **traffic)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as file:
        file.write(report.model_dump_json())
    try:
        os.replace(file.name, path)
    finally:
        Path(file.name).unlink(missing_ok=True)


def meter(app):
    """The existing application meter tracks estimates across all model attempts."""
    from raksha.config import settings
    from raksha.db import Meter

    with app.state.session_factory() as db:
        row = db.get(Meter, 1)
        if row:
            return Usage(
                calls=row.calls,
                reserved_eur=row.reserved_eur,
                limit_eur=getattr(settings(), "mistral_budget_eur", None),
            )
    return None


def attach(app, path=REPORT, usage_source=meter, *, publisher=None):
    """Add bounded aggregates and write them off the request path."""
    from raksha.signals import Signals, current

    security = Window()
    security_available = True
    traffic = {name: deque(maxlen=2000) for name in ROUTES.values()}
    original = app.router.lifespan_context

    async def report():
        while True:
            start = time.monotonic()
            try:
                usage = await asyncio.to_thread(usage_source, app)
            except Exception:  # noqa: BLE001 - never expose raw provider or database errors
                usage = None
            now = time.monotonic()
            times = {key: [] for key in traffic}
            snapshot = {
                name: aggregate(
                    rows, now=now, durations=times[name] if publisher else None
                )
                for name, rows in traffic.items()
            }
            view = security.snapshot() if security_available else None
            snapshot["security"] = view
            guard = getattr(app.state, "monitor", None)
            if guard is not None:
                if view is not None:
                    # Use the same window and thresholds as the dashboard, in memory.
                    # Neither a modified snapshot file nor a client can issue a command.
                    checks = detections({"security": {"counts": view.counts}})
                    critical = any(item["state"] == "failed" for item in checks)
                    guard.assess(
                        flagged=sum(
                            item["state"] in ("failed", "warning") for item in checks
                        ),
                        critical=critical,
                        priorities={
                            item["id"]: item["count"]
                            for item in checks
                            if item["state"] == ("failed" if critical else "warning")
                        },
                    )
                snapshot["protection"] = Protection.model_validate(guard.protection())
            if publisher is not None:
                # Each export is disposable. A failed transfer cannot stall requests or
                # cause a retry backlog. The reader detects silence via the worker TTL.
                times["requests"] = sorted(row[1] for row in security.samples)
                with suppress(Exception):
                    await publisher.publish(int(time.time()), snapshot, usage, times)
            else:
                with suppress(OSError):
                    await asyncio.to_thread(publish, path, snapshot, usage)
            await asyncio.sleep(
                max(0.01, PUBLISH_INTERVAL - (time.monotonic() - start))
            )

    @asynccontextmanager
    async def lifespan(application):
        async with original(application) as state:
            task = asyncio.create_task(report())
            try:
                yield state
            finally:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task

    app.router.lifespan_context = lifespan

    @app.middleware("http")
    async def record(request, call_next):
        nonlocal security_available
        signals = Signals()
        token = current.set(signals)
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            current.reset(token)
            route = getattr(request.scope.get("route"), "path", "")
            # Never let an instrumentation fault change a banking response.
            if route.startswith("/api/") or status >= 400:
                try:
                    security.record(route, request.method, status, signals)
                except Exception:  # noqa: BLE001 - mark coverage unavailable until restart
                    security_available = False
            if request.method == "POST" and route in ROUTES:
                end = time.monotonic()
                traffic[ROUTES[route]].append(
                    (end, status, round(1000 * (end - signals.started)))
                )

    return app


def create_app():
    """Optional factory for a local API process. No new public routes."""
    from raksha.main import create_app as bank

    return attach(bank())
