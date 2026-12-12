"""One bounded, replaceable snapshot per cloud API process."""

import math
import time
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .observe import ROUTES, Protection, Summary, Traffic
from .security import RULES, Security, detections

TTL = 20
MAX_WORKERS = 16
MAX_BYTES = 256 * 1024
WorkerID = Annotated[str, Field(pattern=r"^[a-f0-9]{16}$")]
BankID = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
Duration = Annotated[int, Field(ge=0, le=86_400_000)]
RouteTimes = Annotated[list[Duration], Field(max_length=2000)]


class WireModel(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")


class Times(WireModel):
    requests: list[Duration] = Field(max_length=5000)
    login: RouteTimes
    chat: RouteTimes
    web_confirm: RouteTimes


class Frame(WireModel):
    bank: BankID
    worker: WorkerID
    report: Summary
    times: Times

    @model_validator(mode="after")
    def consistent(self):
        security = self.report.security
        if not security or security.requests != len(self.times.requests):
            raise ValueError("Incomplete observation")
        n = security.requests
        if (
            security.failures > n
            or len(security.entries) > n
            or any(not 0 <= count <= n for count in security.counts.values())
            or any(not 0 <= self.report.at - e.at <= 301 for e in security.entries)
        ):
            raise ValueError("Inconsistent security totals")
        for key in ROUTES.values():
            route = getattr(self.report, key)
            if (
                route.total != len(getattr(self.times, key))
                or route.accepted + route.rejected + route.errors > route.total
            ):
                raise ValueError("Inconsistent traffic totals")
        return self


class Source(WireModel):
    worker: WorkerID
    at: int
    requests: int = Field(ge=0, le=5000)
    failures: int = Field(ge=0, le=5000)


class View(WireModel):
    bank: BankID
    at: int
    expected: int = Field(ge=1, le=MAX_WORKERS)
    workers: list[Source] = Field(max_length=MAX_WORKERS)
    report: Summary | None

    @model_validator(mode="after")
    def consistent(self):
        if len({s.worker for s in self.workers}) != len(self.workers):
            raise ValueError("Repeated source")
        if self.workers:
            if (
                not self.report
                or not self.report.security
                or self.report.at != max(s.at for s in self.workers)
                or self.report.security.requests
                != sum(s.requests for s in self.workers)
                or any(not 0 <= self.at - s.at <= TTL for s in self.workers)
                or any(
                    not 0 <= self.at - e.at <= 321 for e in self.report.security.entries
                )
            ):
                raise ValueError("Invalid worker coverage")
        elif self.report is not None:
            raise ValueError("Unexpected report")
        return self


def pooled(frames):
    """Combine the current worker windows, never sum successive publications."""

    def p95(key):
        values = sorted(ms for f in frames for ms in getattr(f.times, key))
        return values[math.ceil(0.95 * len(values)) - 1] if values else None

    traffic = {}
    for key in ROUTES.values():
        rows = [getattr(f.report, key) for f in frames]
        traffic[key] = Traffic(
            **{
                name: sum(getattr(row, name) for row in rows)
                for name in ("total", "accepted", "rejected", "errors")
            },
            p95=p95(key),
        )
    windows = [f.report.security for f in frames]
    entries = sorted(
        (entry for window in windows for entry in window.entries),
        key=lambda entry: entry.at,
        reverse=True,
    )
    security = Security(
        counts={key: sum(w.counts[key] for w in windows) for key in RULES},
        entries=entries[:40],
        requests=sum(w.requests for w in windows),
        failures=sum(w.failures for w in windows),
        p95=p95("requests"),
        capped=any(w.capped for w in windows),
    )
    # The model meter lives in one shared database. Never sum replica copies.
    latest = max(
        frames,
        key=lambda f: (f.report.at, f.report.usage.calls if f.report.usage else -1),
    ).report
    guards = [f.report.protection for f in frames]
    guard = None
    if all(guards):
        guard = Protection(
            last_scan=min(g.last_scan or 0 for g in guards) or None,
            assessed=min(g.assessed or 0 for g in guards) or None,
            flagged=sum(
                c["state"] in ("failed", "warning")
                for c in detections({"security": {"counts": security.counts}})
            ),
            interval=min(g.interval for g in guards),
            holds=sum(g.holds for g in guards),
            closed_reviews=sum(g.closed_reviews for g in guards),
            pauses_enabled=all(g.pauses_enabled for g in guards),
        )
    return Summary(
        at=latest.at, security=security, usage=latest.usage, protection=guard, **traffic
    )


class Pool:
    """Single collector process. No identifiers or samples are persisted."""

    def __init__(self, bank, expected):
        if not 1 <= expected <= MAX_WORKERS:
            raise ValueError("Expected 1 to 16 API workers")
        self.bank = bank
        self.expected = expected
        self.frames = {}

    def expire(self, now):
        self.frames = {
            key: f for key, f in self.frames.items() if 0 <= now - f.report.at <= TTL
        }

    def put(self, frame):
        now = int(time.time())
        self.expire(now)
        previous = self.frames.get(frame.worker)
        if (
            frame.bank != self.bank
            or not 0 <= now - frame.report.at <= TTL
            or (previous and previous.report.at >= frame.report.at)
            or (not previous and len(self.frames) >= MAX_WORKERS)
        ):
            return False
        self.frames[frame.worker] = frame
        return True

    def view(self):
        now = int(time.time())
        self.expire(now)
        frames = list(self.frames.values())
        return View(
            bank=self.bank,
            at=now,
            expected=self.expected,
            workers=[
                Source(
                    worker=f.worker,
                    at=f.report.at,
                    requests=f.report.security.requests,
                    failures=f.report.security.failures,
                )
                for f in frames
            ],
            report=pooled(frames) if frames else None,
        )
