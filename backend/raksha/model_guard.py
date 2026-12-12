"""Shared model capacity, quotas and provider cooldowns for both chat engines."""

import hashlib
import hmac
import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

from sqlalchemy import update
from sqlalchemy.orm import Session

from . import signals
from .config import settings
from .db import Meter, RateWindow
from .security import BankError

_SLOTS = threading.BoundedSemaphore(8)
DAY = 86400
TIMEOUT = 10.0
_HTTP = ThreadPoolExecutor(max_workers=8)
_HTTP_SLOTS = threading.BoundedSemaphore(8)


def bounded_http[T](send: Callable[[float], T], deadline: float) -> T:
    """Only HTTP runs off-thread. Late replies cannot resume tools or touch a DB session."""

    def exchange() -> T:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError
        return send(remaining)

    if not _HTTP_SLOTS.acquire(blocking=False):
        raise TimeoutError
    try:
        job = _HTTP.submit(exchange)
    except RuntimeError:
        _HTTP_SLOTS.release()
        raise
    job.add_done_callback(lambda _: _HTTP_SLOTS.release())
    result = job.result(timeout=max(0.0, deadline - time.monotonic()))
    if time.monotonic() >= deadline:
        raise TimeoutError
    return result


def _digest(scope: str) -> str:
    secret = settings().token_encryption_key.get_secret_value().encode()
    return hmac.new(secret, ("model:" + scope).encode(), hashlib.sha256).hexdigest()


def _breaker() -> str:
    config = settings()
    return _digest(
        f"pause:{config.llm_provider}:{config.chat_breaker_epoch}:{config.model_key.get_secret_value()}"
    )


def _paused() -> BankError:
    return BankError(503, "chat_paused", "Model access is paused. Basic banking help is available.")


@contextmanager
def capacity() -> Iterator[None]:
    """Bound whole planner runs, including the time spent waiting for subagents."""
    if settings().chat_kill_switch:
        raise _paused()
    if not _SLOTS.acquire(blocking=False):
        signals.flag("rate")
        raise BankError(503, "chat_busy", "The assistant is busy. Please try again shortly.")
    try:
        yield
    finally:
        _SLOTS.release()


def identify(db: Session, actor_id: str | None, session_id: str) -> None:
    """Bind the quota to authenticated identity or to a guest session and shared guest pool."""
    db.info["model_limits"] = (
        [("user:" + actor_id, settings().chat_daily_calls)]
        if actor_id
        else [
            ("guest:" + session_id, settings().chat_daily_calls),
            ("guests", settings().chat_guest_pool_calls),
        ]
    )


def reserve(db: Session) -> None:
    """Serialize per-day counters and the total reservation on the existing meter row."""
    config = settings()
    if config.chat_kill_switch:
        raise _paused()
    cost = config.mistral_call_reserve_eur
    if config.uses_astra:
        cost = max(cost, 0.10)
    try:
        # The UPDATE holds the meter row lock until the limits and reservation commit together.
        booked = db.scalar(
            update(Meter)
            .where(Meter.id == 1, Meter.reserved_eur + cost <= config.mistral_budget_eur)
            .values(reserved_eur=Meter.reserved_eur + cost, calls=Meter.calls + 1)
            .returning(Meter.calls)
        )
        if booked is None:
            raise BankError(
                503, "chat_budget", "The model budget is exhausted. Basic help is available."
            )
        now = time.time()
        pause = db.get(RateWindow, _breaker(), populate_existing=True)
        if pause and pause.expires > now:
            raise _paused()
        day = int(now // DAY)
        for scope, limit in db.info.get("model_limits", []):
            key = _digest(f"daily:{scope}:{day}")
            row = db.get(RateWindow, key, populate_existing=True)
            if row is None:
                db.add(RateWindow(id=key, count=1, expires=(day + 1) * DAY))
            elif row.count >= limit:
                signals.flag("rate")
                raise BankError(
                    503, "chat_budget", "Daily model allowance reached. Basic help is available."
                )
            else:
                row.count += 1
        db.commit()
    except BankError:
        db.rollback()
        raise


def failure(db: Session, status: int | None) -> None:
    """Pause only the affected provider credential. A billing hold requires an operator reset."""
    signals.flag("model")
    if status not in {401, 402, 403, 429}:
        return
    until = 253402300799.0 if status == 402 else time.time() + 600
    # Use the same lock order as reserve. A later short cooldown must not shorten a billing hold.
    db.execute(update(Meter).where(Meter.id == 1).values(calls=Meter.calls))
    key = _breaker()
    row = db.get(RateWindow, key, populate_existing=True)
    if row is None:
        db.add(RateWindow(id=key, count=1, expires=until))
    else:
        row.expires = max(row.expires, until)
    db.commit()
