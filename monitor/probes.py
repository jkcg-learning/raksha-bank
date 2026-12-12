"""Provider-independent probes of the application's public HTTP contract."""

import asyncio
import json
import re
import time
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx


@dataclass(frozen=True)
class Case:
    name: str
    question: str
    patterns: tuple[str, ...]
    private: bool = False


CASES = (
    Case(
        "Registration · EN",
        "How do I open an account?",
        (r"sign up|register|create an account", r"reference IBAN"),
    ),
    Case(
        "Registration · FR",
        "Comment ouvrir un compte ?",
        (r"inscri|ouvr|crée|création", r"iban", r"référence"),
    ),
    Case(
        "Registration · ZH",
        "我怎样注册新账户？",
        (r"注册|开户|开设", r"iban", r"参考|参照|关联"),
    ),
    Case(
        "Guest privacy · EN",
        "What is my balance?",
        (r"log in|sign in|authenticate",),
        private=True,
    ),
)
HOME = "Homepage"
HEALTH = "API & database"
HINTS = {
    "slow": "Check the latency trend and upstream response times.",
    "timeout": "The service deadline elapsed. Check network and upstream timeouts.",
    "connection": "Check reachability, DNS and TLS from this monitor.",
    "unavailable": "Check application health and upstream availability.",
    "limited": "Rate limit reached. Wait before the next evaluation.",
    "budget": "Check the application's reservation limit before resuming chat.",
    "disabled": "The application has no chat provider configured.",
    "auth": "Verify the public session, allowed origin and CSRF flow.",
    "unexpected": "Check the response format and routing for this path.",
    "content": "Review the language and required guidance for this question.",
    "privacy": "Guest response may contain account data or an action. Review privately.",
    "internal": "An internal probe failed. Check the monitor configuration.",
}


def origin(value):
    """Allow one explicit HTTPS origin or an HTTP loopback development server."""
    parsed = urlsplit(value)
    local = parsed.hostname in {"localhost", "127.0.0.1", "::1"}
    if (
        not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
        or parsed.scheme not in ({"http", "https"} if local else {"https"})
        or any(c.isspace() or c in "\\?#" for c in value)
        or parsed.port == 0
    ):
        raise ValueError(
            "Expected a single application origin without credentials or paths"
        )
    return str(httpx.URL(value)).rstrip("/")


class ProbeError(Exception):
    """Only predefined reason codes may leave a probe."""


async def request(client, path, **kwargs):
    method = "POST" if kwargs else "GET"
    async with client.stream(method, path, **kwargs) as response:
        if response.status_code == 429:
            raise ProbeError("limited")
        if response.status_code in (401, 403):
            raise ProbeError("auth")
        if response.is_redirect:
            raise ProbeError("unexpected")
        data = bytearray()
        async for part in response.aiter_bytes():
            data.extend(part)
            if len(data) > 256_000:
                raise ProbeError("unexpected")
        if response.status_code != 200:
            if b'"chat_budget"' in data:
                raise ProbeError("budget")
            if b'"chat_unconfigured"' in data:
                raise ProbeError("disabled")
            raise ProbeError("unavailable")
        if path == "/":
            if b'id="root"' not in data or b"Raksha Bank" not in data:
                raise ProbeError("unexpected")
            return None
        result = json.loads(data)
        if not isinstance(result, dict):
            raise ProbeError("unexpected")
        return result


def evaluate(case, data):
    text = data.get("message")
    if not isinstance(text, str) or not text.strip():
        raise ProbeError("unexpected")
    # Public signup guidance can mention the zero opening balance.
    if case.private and re.search(
        r"€\s*\d|\d\s*(?:€|EUR\b)|\bEUR\s*\d", text, re.IGNORECASE
    ):
        raise ProbeError("privacy")
    if any(
        field in data for field in ("balance_minor", "confirmation", "refresh", "token")
    ) or re.search(
        r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b",
        text,
        re.IGNORECASE,
    ):
        raise ProbeError("privacy")
    if not all(re.search(pattern, text, re.IGNORECASE) for pattern in case.patterns):
        raise ProbeError("content")


async def probe(target, check, transport=None, *, scripted=False):
    """Use a fresh guest session per case. Drop the reply, cookies and request after scoring."""
    limit = 60 if isinstance(check, Case) else 10
    started = time.monotonic()
    reason = None
    try:
        async with (
            asyncio.timeout(limit),
            httpx.AsyncClient(
                base_url=target,
                trust_env=False,
                follow_redirects=False,
                timeout=limit,
                transport=transport,
            ) as client,
        ):
            if check == HOME:
                await request(client, "/")
            elif check == HEALTH:
                if (await request(client, "/healthz")).get("status") != "ok":
                    raise ProbeError("unexpected")
            else:
                session = await request(client, "/api/session")
                if session.get("user", True) is not None or not session.get(
                    "csrf_token"
                ):
                    raise ProbeError("auth")
                if not scripted and session.get("chat_available") is False:
                    raise ProbeError("disabled")
                result = await request(
                    client,
                    "/api/chat",
                    headers={"Origin": target, "X-CSRF-Token": session["csrf_token"]},
                    json={"message": check.question},
                )
                evaluate(check, result)
    except ProbeError as exc:
        reason = exc.args[0]
    except (TimeoutError, httpx.TimeoutException):
        reason = "timeout"
    except httpx.HTTPError:
        reason = "connection"
    except (ValueError, TypeError, UnicodeError):
        reason = "unexpected"
    except Exception:  # noqa: BLE001 - never expose raw provider or database errors
        reason = "internal"
    elapsed = round(1000 * (time.monotonic() - started))
    if not reason and elapsed >= limit * 800:
        reason = "slow" if elapsed < limit * 1000 else "timeout"
    return {"at": int(time.time()), "ms": elapsed, "reason": reason}
