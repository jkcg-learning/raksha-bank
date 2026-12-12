"""Bounded in-process security counters and sanitized, short-lived request timelines."""

import secrets
import time
from collections import Counter, OrderedDict, deque
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# The rules describe local triage thresholds, independent of the model provider.
RULES = {
    "denied": (
        "Access denials",
        5,
        "warning",
        "Five or more HTTP 401 or 403 responses across the worker in five minutes. Expired sessions and typing mistakes also count.",
        "Compare login and account traces. Check session expiry and allowed origins before attributing the spike to abuse.",
    ),
    "login": (
        "Failed sign-ins",
        3,
        "warning",
        "Three login responses with HTTP 401 across this worker in five minutes. Many different users can contribute.",
        "Check the login service and recent account changes. Never block a shared network on this count alone.",
    ),
    "boundary": (
        "Origin and CSRF failures",
        1,
        "warning",
        "The bank rejected a write because the origin or session proof failed. Old tabs and proxy configuration can cause these failures.",
        "Review the frontend origin and session rotation. Keep the write protection enabled.",
    ),
    "unknown": (
        "Unexpected routes",
        5,
        "warning",
        "Five unmatched paths or unsupported HTTP methods. Missing account records on a valid route are excluded. Stale clients can look like route discovery.",
        "Check the latest frontend build, proxy routing and allowed methods. Look for simultaneous denials.",
    ),
    "invalid": (
        "Rejected inputs",
        5,
        "warning",
        "Five malformed, oversized, unsupported or invalid requests (400, 413, 415 or 422). This can indicate probing or ordinary form errors.",
        "Inspect the operation type and status. Reproduce with synthetic data before changing validation.",
    ),
    "limited": (
        "Rate limiting",
        1,
        "warning",
        "Any HTTP 429. This includes bank or application limits. A shared venue network can affect many legitimate users.",
        "Check the traffic window and pause optional probes. Keep normal access available.",
    ),
    "server": (
        "Server failures",
        1,
        "warning",
        "Any HTTP 5xx or unhandled request failure in the observed worker. A dependency outage or a programming error can also be the cause.",
        "Open the matching traces and check the first failed stage. Review dependency health and recent changes privately.",
    ),
    "identity": (
        "Identity and admin denials",
        1,
        "failed",
        "A role or account status check failed, a protected update was refused, or an admin operation returned 401 or 403. No identity is recorded.",
        "Privately verify role and status with the owner. Check for recent legitimate revocations.",
    ),
    "membership": (
        "Record access refusals",
        1,
        "warning",
        "The requested document or scheduled payment was absent from the authorized account’s records. A deleted record or a stale tab can also explain this.",
        "Check account selection and record freshness. Verify membership checks are enforced on the server.",
    ),
    "admin": (
        "Account and rights changes",
        1,
        "warning",
        "A successful admin create or update, including category, limit, status or closure. A successful response alone cannot establish misuse.",
        "Match the time and action with an approved change. Escalate unexpected updates privately.",
    ),
    "prompt": (
        "Prompt injection indicators",
        1,
        "warning",
        "Likely instruction overrides or secret requests in chat or the first 16,384 characters of an uploaded or selected invoice. English, French and Chinese phrase rules can miss variants or flag quotations.",
        "Review model and authorization spans. A match does not prove that a tool ran. Repeated direct instructions to bypass checks can pause payments in the originating session.",
    ),
    "model": (
        "Model and provider alerts",
        1,
        "warning",
        "The bank rejected a model response, stopped a tool call or encountered a provider error. A signal alone does not establish misuse.",
        "Check the allowed tools and provider status. Resolve billing before resetting a pause. Verify basic chat separately.",
    ),
    "credential": (
        "Credential exposure risk",
        1,
        "failed",
        "Recognized credential formats in chat input or a translation, or credential fields removed from bank results. A match can be a false positive and does not prove disclosure.",
        "Check containment and review the affected integration privately. Coordinate rotation with the owner if exposure is confirmed.",
    ),
    "approval": (
        "Payment review conflicts",
        1,
        "warning",
        "An approval was rejected for an expired, unavailable or mismatched draft. Switching accounts or channels can cause this.",
        "Check the selected client and approved details. Reconcile any uncertain outcome before preparing another transfer.",
    ),
    "outflow": (
        "Transfer activity",
        3,
        "warning",
        "Three or more newly completed app transfers across this worker. Includes web and chat, excluding cached confirmation replays. Counts do not establish fraud.",
        "Compare bookings against authorized transfers in the authoritative ledger. Check balance gaps and uncertain results.",
    ),
    "gap": (
        "Unexplained balance drops",
        1,
        "failed",
        "A later account read is lower than the previous balance minus locally observed completed transfers. The comparison lasts five minutes. Scheduled, concurrent or external payments may explain it.",
        "Reconcile with the master bank. Never infer a confirmed loss or send a compensating transfer from this signal alone.",
    ),
    "uncertain": (
        "Unconfirmed transfers",
        1,
        "failed",
        "The application stored an unknown payment result after submission. The transfer may have been booked even though confirmation failed.",
        "Check the ledger before acting. The application holds that draft and will not submit it again.",
    ),
    "draft": (
        "Payment reviews opened",
        None,
        "info",
        "New web and chat payment drafts, excluding read-only invoice checks.",
        "Compare with booked transfers and review conflicts. A draft by itself moves no money.",
    ),
    "risk": (
        "Payment warnings",
        1,
        "warning",
        "A review or invoice check found urgency, changed details, a large share of available funds or a recent matching payment.",
        "Check the supplier and reconcile recent payments independently. This is a review signal only.",
    ),
    "pause": (
        "Session payment pauses",
        1,
        "warning",
        "The API paused payments for one verified session following repeated violations. The count covers new pauses, not currently active sessions.",
        "Review the related traces. Other sessions continue normally. An expired pause does not reinstate discarded reviews.",
    ),
    "contained": (
        "Automatic safeguards",
        None,
        "info",
        "Requests where a credential was masked, a translation replaced with safe text, a sensitive field removed or an uncertain payment held. Each request counts once.",
        "Check the corresponding signal. No automatic account suspension, fund reversal or code deployment occurs.",
    ),
}
WINDOW = 300


class Span(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    name: Literal["identity", "bank", "model", "payment"]
    start: int = Field(ge=0)
    ms: int = Field(ge=0)
    ok: bool


class Entry(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    trace: str = Field(pattern=r"^[a-f0-9]{16}$")
    at: int
    operation: Literal[
        "Login",
        "Chat",
        "Payment",
        "Admin",
        "Documents",
        "Session",
        "Schedule",
        "Account",
        "Other",
    ]
    status: int = Field(ge=100, le=599)
    ms: int = Field(ge=0)
    flags: list[Literal[*RULES]] = Field(max_length=len(RULES))
    spans: list[Span] = Field(max_length=12)


class Security(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    counts: dict[Literal[*RULES], int] = Field(min_length=len(RULES))
    entries: list[Entry] = Field(max_length=40)
    requests: int = Field(ge=0)
    failures: int = Field(ge=0)
    p95: int | None = Field(ge=0)
    capped: bool


def operation(route):
    for prefix, name in (
        ("/api/login", "Login"),
        ("/api/chat", "Chat"),
        ("/api/transfers", "Payment"),
        ("/api/admin", "Admin"),
        ("/api/documents", "Documents"),
        ("/api/session", "Session"),
        ("/api/scheduled", "Schedule"),
        ("/api/account", "Account"),
    ):
        if route.startswith(prefix):
            return name
    return "Other"


class Window:
    """Only numeric samples, allowlisted events and process-local balance comparisons."""

    def __init__(self):
        self.samples = deque(maxlen=5000)
        self.entries = deque(maxlen=40)
        self.balances = OrderedDict()

    def expire(self, now):
        for rows in (self.samples, self.entries):
            while rows and rows[0][0] <= now - WINDOW:
                rows.popleft()
        while self.balances and next(iter(self.balances.values()))[0] <= now - WINDOW:
            self.balances.popitem(last=False)

    def record(self, route, method, status, signals):
        now = time.monotonic()
        self.expire(now)
        op = operation(route)
        flags = signals.flags.intersection(RULES)
        if status == 401 and op == "Login":
            flags.add("login")
        if status in (401, 403):
            flags.add("denied")
            if op == "Admin":
                flags.add("identity")
        if status == 405 or (status == 404 and not route):
            flags.add("unknown")
        if status in (400, 413, 415, 422):
            flags.add("invalid")
        if status == 429:
            flags.add("limited")
        if status >= 500:
            flags.add("server")
        if (
            op == "Admin"
            and method in ("PATCH", "POST", "DELETE")
            and 200 <= status < 300
        ):
            flags.add("admin")
        if signals.sent:
            flags.add("outflow")
        if signals.account is not None and signals.balance is not None:
            prior = self.balances.pop(signals.account, None)
            if prior and signals.started >= prior[0] and signals.balance < prior[1]:
                flags.add("gap")
            # Drop both baselines when the observations overlap.
            if not prior or signals.started >= prior[0]:
                self.balances[signals.account] = (now, signals.balance - signals.sent)
            if len(self.balances) > 512:
                self.balances.popitem(last=False)
        duration = round((now - signals.started) * 1000)
        self.samples.append((now, duration, status >= 500, flags))
        spans = [
            Span(name=name, start=start, ms=ms, ok=ok)
            for name, start, ms, ok in signals.spans
            if name in ("identity", "bank", "model", "payment")
        ]
        entry = Entry(
            trace=secrets.token_hex(8),
            at=int(time.time()),
            operation=op,
            status=status,
            ms=duration,
            flags=sorted(flags),
            spans=sorted(spans, key=lambda s: s.start),
        )
        self.entries.append((now, entry))

    def snapshot(self):
        self.expire(time.monotonic())
        counts = Counter(flag for _, _, _, flags in self.samples for flag in flags)
        durations = sorted(row[1] for row in self.samples)
        return Security(
            counts={name: counts[name] for name in RULES},
            requests=len(durations),
            failures=sum(row[2] for row in self.samples),
            p95=durations[(len(durations) * 95 - 1) // 100] if durations else None,
            entries=[row[1] for row in reversed(self.entries)],
            capped=len(self.samples) == self.samples.maxlen,
        )


def detections(telemetry):
    security = telemetry and telemetry.get("security")
    items = []
    for key, (title, threshold, severity, description, action) in RULES.items():
        count = security["counts"].get(key) if security else None
        state = "unmeasured" if count is None else "ok"
        if count and threshold is None:
            state = "info"
        elif threshold and count is not None and count >= threshold:
            state = severity
        items.append(
            {
                "id": key,
                "name": title,
                "count": count,
                "state": state,
                "description": description,
                "action": action,
            }
        )
    return items
