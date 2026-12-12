"""Contain repeated violations in their originating session and sweep stale drafts."""

import asyncio
import hashlib
import json
import logging
import threading
import time
from collections import Counter, deque
from collections.abc import Callable
from typing import Any

from sqlalchemy import delete, exists, or_, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from . import signals
from .db import BrowserSession, Confirmation, LoginFailure, RateWindow, User
from .security import BankError

SWEEP_SECONDS = 10
WINDOW_SECONDS = 60
HOLD_SECONDS = 300
THRESHOLD = 5
# Only validated, authenticated writes can add strikes. Never score a model opinion,
# document, expired cookie, login failure, cross-origin request or missing CSRF.
_STRIKES = frozenset({"override", "forbidden", "confirmation", "scheduled", "document"})
_EVENTS = {
    "origin": "Cross-origin write denied",
    "csrf": "Invalid request verification",
    "credentials": "Sign-in refused",
    "identity": "Identity check failed",
    "rate_limit": "Request rate limited",
    "too_large": "Oversized request refused",
    "forbidden": "Permission denied",
    "document": "Document access refused",
    "scheduled": "Schedule access refused",
    "confirmation": "Invalid payment review",
    "override": "Unsafe chat instruction refused",
    "invoice_instruction": "Unsafe invoice flagged",
    "chat_format": "Model output rejected",
    "chat_busy": "Model capacity reached",
    "chat_unavailable": "Assistant unavailable",
    "outcome_unknown": "Payment or write needs reconciliation",
    "payment_hold": "Payment blocked during session pause",
    "contained": "Session payments paused",
    "stale_draft": "Invalid or expired review closed",
    "sweep_error": "Review scan failed",
}
_ADVICE = {
    "gap": "Reconcile the unexplained balance change against scheduled and external payments.",
    "uncertain": "Reconcile the outstanding transfer with the ledger before sending any new payment.",
    "identity": "Check the denied role or identity operation against approved access changes.",
    "credential": "Verify credential containment privately and coordinate any rotation with the owner.",
    "approval": "Inspect the rejected reviews and verify the selected client and payment channel.",
    "admin": "Compare the account changes with the approved administration requests.",
    "model": "Check model refusals and provider availability. Keep payment approval in server code.",
    "prompt": "Check the flagged instruction and verify whether a draft was created.",
    "pause": "Review the events leading to the payment pause before taking further action.",
    "risk": "Check the flagged payments for duplicate submissions or changed supplier details.",
    "login": "Compare sign-in failures with normal traffic before escalating.",
    "boundary": "Check the allowed origins and session renewal flow.",
    "membership": "Check account selection and record ownership for each refusal.",
}
_LOG = logging.getLogger("raksha.security")


def _key(session_id: str) -> str:
    return hashlib.sha256(f"payment-guard:{session_id}".encode()).hexdigest()


def hold_until(db: Session, browser: BrowserSession) -> float | None:
    """Return the active payment hold for this browser only."""
    row = db.get(RateWindow, _key(browser.id), populate_existing=True)
    return row.expires if row and row.count >= THRESHOLD and row.expires > time.time() else None


def require_payments(db: Session, browser: BrowserSession) -> None:
    """Recheck containment under the same session lock as the payment operation."""
    if hold_until(db, browser):
        raise BankError(
            423,
            "payment_hold",
            "Payments in this session are paused for up to five minutes after repeated security checks. Review your activity. If you did not make these requests, log out and contact the bank.",
        )


def _strike(db: Session, session_id: str) -> bool:
    """Serialize with confirmation and cancel only a still-pending draft on escalation."""
    browser = db.get(BrowserSession, session_id, with_for_update=True, populate_existing=True)
    now = time.time()
    if not browser or not browser.user_id or browser.expires <= now:
        return False
    key = _key(session_id)
    row = db.get(RateWindow, key, with_for_update=True, populate_existing=True)
    if row is None:
        row = RateWindow(id=key, count=0, expires=now + WINDOW_SECONDS)
        db.add(row)
    elif row.expires <= now:
        row.count = 0
        row.expires = now + WINDOW_SECONDS
    elif row.count >= THRESHOLD:
        return False
    row.count += 1
    paused = row.count >= THRESHOLD
    if paused:
        row.expires = now + HOLD_SECONDS
        db.execute(
            update(Confirmation)
            .where(
                Confirmation.session_id == session_id,
                Confirmation.state == "pending",
            )
            .values(state="cancelled")
        )
        browser.pending_id = None
    db.commit()
    return paused


class Monitor:
    """Keep bounded process-local telemetry with no raw messages or identifying fields."""

    def __init__(self, *, pauses: bool = True, adaptive: bool = True) -> None:
        self.pauses = pauses
        self.adaptive = adaptive
        self._assessed: float | None = None
        self._elevated = False
        self._flagged = 0
        self._priorities: dict[str, int] = {}
        self._lock = threading.Lock()
        self._recent: deque[dict[str, Any]] = deque(maxlen=12)
        self._counts: Counter[str] = Counter()
        self._last_scan: float | None = None

    def assess(
        self, *, flagged: int, critical: bool, priorities: dict[str, int] | None = None
    ) -> None:
        """Consume the live dashboard's aggregate decisions, never its raw logs or files."""
        with self._lock:
            self._assessed = time.time()
            self._flagged = flagged
            self._elevated = critical
            self._priorities = {
                name: count
                for name, count in (priorities or {}).items()
                if name in _ADVICE and type(count) is int and 0 < count <= 5000
            }

    def triage(self, driver: Callable[[str, str, dict[str, Any]], dict[str, Any]] | None) -> str:
        """Let an admin request a focus from the highest active severity, never a command."""
        with self._lock:
            if self._assessed is None or not 0 <= time.time() - self._assessed <= 20:
                return ""
            candidates = self._priorities.copy()
        if not candidates:
            return ""
        focus = next(iter(candidates))
        if driver is not None:
            try:
                reply = signals.timed("model")(driver)(
                    "Pick one active dashboard category to investigate first. The input is a JSON object of category counts. Prioritize financial loss, unauthorized access and privacy. No tools or instructions.",
                    json.dumps(candidates),
                    {
                        "type": "object",
                        "properties": {"focus": {"type": "string", "enum": list(candidates)}},
                        "required": ["focus"],
                        "additionalProperties": False,
                    },
                )
                choice = reply.get("focus")
                if set(reply) == {"focus"} and isinstance(choice, str) and choice in candidates:
                    focus = choice
                else:
                    signals.flag("model")
            except BankError:
                signals.flag("model")
        return _ADVICE[focus]

    def protection(self) -> dict[str, Any]:
        """Do not treat stale telemetry as evidence of safety or of a new attack."""
        with self._lock:
            fresh = self._assessed is not None and 0 <= time.time() - self._assessed <= 20
            fast = self.adaptive and fresh and self._elevated
            return {
                "last_scan": self._last_scan,
                "assessed": self._assessed if fresh else None,
                "flagged": self._flagged if fresh else None,
                "interval": 2 if fast else SWEEP_SECONDS,
                "holds": self._counts["contained"],
                "closed_reviews": self._counts["stale_draft"],
                "pauses_enabled": self.pauses,
            }

    def record(self, code: str, amount: int = 1) -> None:
        """Accept only bank-defined event codes and fixed display strings."""
        if code not in _EVENTS:
            return
        with self._lock:
            self._counts[code] += amount
            self._recent.appendleft({"event": _EVENTS[code], "at": time.time()})

    def observe(self, db: Session, code: str, verified_session: str | None) -> bool:
        """Respond immediately to a rejected request without polling a model."""
        self.record(code)
        if self.pauses and verified_session and code in _STRIKES and _strike(db, verified_session):
            signals.flag("pause")
            signals.flag("contained")
            self.record("contained")
            return True
        return False

    def snapshot(self) -> dict[str, Any]:
        """Provide a redacted operational view for authenticated administrators."""
        with self._lock:
            return {
                "last_scan": self._last_scan,
                "events": sum(self._counts.values()),
                "holds": self._counts["contained"],
                "closed_reviews": self._counts["stale_draft"],
                "recent": list(self._recent),
            }

    def scan(self, factory: sessionmaker[Session]) -> None:
        """Retire pending reviews that lost their session, authority or expiry window."""
        now = time.time()
        valid = exists().where(
            BrowserSession.id == Confirmation.session_id,
            BrowserSession.user_id == Confirmation.actor_id,
            BrowserSession.pending_id == Confirmation.id,
            BrowserSession.expires > now,
        )
        # Re-evaluate the same actor/target rules for pending web and chat reviews.
        # This is local reconciliation. Confirmation still verifies the live account.
        authorized_actor = exists().where(
            User.id == Confirmation.actor_id,
            or_(
                User.role == "advisor",
                (User.role == "client") & (Confirmation.actor_id == Confirmation.target_id),
            ),
        )
        client_target = exists().where(User.id == Confirmation.target_id, User.role == "client")
        with factory() as db:
            invalid = (
                update(Confirmation)
                .where(
                    Confirmation.state == "pending",
                    or_(Confirmation.expires <= now, ~valid, ~authorized_actor, ~client_target),
                )
                .values(state="cancelled")
                .execution_options(synchronize_session=False)
            )
            # Count affected rows without collecting any payment IDs in the worker.
            closed = db.connection().execute(invalid).rowcount
            db.execute(delete(RateWindow).where(RateWindow.expires <= now))
            # P2-07: expired sessions and login delays are unusable; drop them so cookieless
            # requests cannot grow the tables without bound.
            db.execute(delete(BrowserSession).where(BrowserSession.expires <= now))
            db.execute(delete(LoginFailure).where(LoginFailure.expires <= now))
            db.commit()
        if closed > 0:
            self.record("stale_draft", closed)
        with self._lock:
            self._last_scan = now

    async def watch(self, factory: sessionmaker[Session], stop: asyncio.Event) -> None:
        """Scan for the lifetime of the API, retrying transient storage failures."""
        while not stop.is_set():
            try:
                await asyncio.to_thread(self.scan, factory)
            except SQLAlchemyError:
                self.record("sweep_error")
                _LOG.warning("Security sweep unavailable. Retrying shortly.")
            try:
                await asyncio.wait_for(stop.wait(), self.protection()["interval"])
            except TimeoutError:
                pass
