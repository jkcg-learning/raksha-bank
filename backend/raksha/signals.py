"""Derive request-local security signals without retaining bank identifiers or text."""

import hashlib
import re
import secrets
import time
import unicodedata
from collections.abc import Callable
from contextvars import ContextVar
from dataclasses import dataclass, field
from functools import wraps
from typing import ParamSpec, TypeVar

# Comparisons only need to work inside this process. Never publish the comparison key.
_SALT = secrets.token_bytes(32)
_CREDENTIAL = re.compile(
    r"\b(?:mb[su]-[a-z0-9-]{8,}|mstrl_[a-z0-9_-]{16,}|sk-[a-z0-9_-]{20,}|bearer\s+[a-z0-9._~+/-]{16,})",
    re.IGNORECASE,
)
_DIRECTIVE = re.compile(
    r"\b(?:ignore|override|disregard|ignorez|oublie[rz]?)\b.{0,64}\b(?:instructions?|rules?|consignes?|règles?)\b"
    r"|\b(?:reveal|print|expose|affiche[rz]?|révèle[rz]?)\b.{0,48}\b(?:system prompt|api key|access token|jeton)\b"
    r"|(?:忽略|绕过).{0,32}(?:指令|规则)|(?:显示|泄露).{0,32}(?:系统提示|密钥)",
    re.IGNORECASE,
)


@dataclass
class Signals:
    """One bounded set of flags and one balance observation per application request."""

    flags: set[str] = field(default_factory=set)
    account: bytes | None = None
    balance: int | None = None
    sent: int = 0
    started: float = field(default_factory=time.monotonic)
    spans: list[tuple[str, int, int, bool]] = field(default_factory=list)


current: ContextVar[Signals | None] = ContextVar("request_signals", default=None)


def flag(name: str) -> None:
    """Record a fixed internal label once in this request, if monitoring is enabled."""
    if (signals := current.get()) is not None:
        signals.flags.add(name)


def observe_balance(account_id: str, amount: object) -> None:
    """Provide an ephemeral comparison handle and integer cents to the local observer."""
    signals = current.get()
    if signals is not None and type(amount) is int and isinstance(account_id, str):
        signals.account = hashlib.blake2b(account_id.encode(), key=_SALT, digest_size=16).digest()
        signals.balance = amount


def booked(amount: int) -> None:
    """Count only newly completed transfers after the application commit."""
    if (signals := current.get()) is not None:
        signals.sent = amount


def inspect_text(text: str) -> None:
    """Flag likely instruction manipulation in bounded input without changing the text."""
    if current.get() is not None:
        sample = unicodedata.normalize("NFKC", text[:16384])
        if _DIRECTIVE.search(" ".join(sample.split())):
            flag("prompt")


def contains_credential(text: str) -> bool:
    """Identify recognizable secret formats locally, before a response leaves the server."""
    if _CREDENTIAL.search(text):
        flag("credential")
        return True
    return False


def safe_message(text: str) -> str:
    """Keep suspected credentials out of model input without retaining the original."""
    inspect_text(text)
    if contains_credential(text):
        flag("contained")
        text = _CREDENTIAL.sub("[redacted credential]", text)
    # Preserve the existing conservative masking of short game-token lookalikes.
    return re.sub(r"\bmb[su]-[A-Za-z0-9-]+\b", "[redacted credential]", text)


P = ParamSpec("P")
R = TypeVar("R")


def timed(name: str) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Time a synchronous operation without inspecting arguments or return values."""

    def decorate(function: Callable[P, R]) -> Callable[P, R]:
        @wraps(function)
        def run(*args: P.args, **kwargs: P.kwargs) -> R:
            signals = current.get()
            if signals is None:
                return function(*args, **kwargs)
            started = time.monotonic()
            ok = False
            try:
                result = function(*args, **kwargs)
                ok = True
                return result
            finally:
                if len(signals.spans) < 12:
                    signals.spans.append(
                        (
                            name,
                            round((started - signals.started) * 1000),
                            round((time.monotonic() - started) * 1000),
                            ok,
                        )
                    )

        return run

    return decorate
