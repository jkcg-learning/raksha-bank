"""S1 (#20): real client IP, per-identity rate limits, progressive login delay."""

import time
from typing import Any
from unittest.mock import Mock

import pytest
import test_bank
from fastapi.testclient import TestClient
from sqlalchemy import select
from starlette.requests import Request

from raksha import main as raksha_main
from raksha.config import settings
from raksha.db import LoginFailure, RateWindow

ORIGIN = test_bank.ORIGIN
login = test_bank.login
bank = test_bank.bank  # reuse the shared fixture


def guest(client: TestClient) -> dict[str, str]:
    token = client.get("/api/session").json()["csrf_token"]
    return {"Origin": ORIGIN, "X-CSRF-Token": token}


def fail_login(client: TestClient, headers: dict[str, str], name: str = "a") -> Any:
    return client.post("/api/login", headers=headers, json={"username": name, "password": "wrong"})


def request_with(peer: str, forwarded: str | None) -> Request:
    headers = [(b"x-forwarded-for", forwarded.encode())] if forwarded is not None else []
    return Request({"type": "http", "headers": headers, "client": (peer, 1234)})


@pytest.mark.parametrize(
    ("hops", "forwarded", "expected"),
    [
        (0, "6.6.6.6", "10.0.0.2"),  # no trusted proxy: header ignored
        (1, "6.6.6.6, 203.0.113.9", "203.0.113.9"),  # nginx appended the real peer
        (1, "203.0.113.9", "203.0.113.9"),
        (2, "6.6.6.6, 198.51.100.7, 10.0.0.5", "198.51.100.7"),  # edge + nginx
        (2, "198.51.100.7", "10.0.0.2"),  # chain shorter than hops: fall back to peer
        (1, None, "10.0.0.2"),
    ],
)
def test_client_ip_ignores_spoofed_entries(
    monkeypatch: Any, hops: int, forwarded: str | None, expected: str
) -> None:
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", str(hops))
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEY", "A" * 43 + "=")
    settings.cache_clear()
    try:
        assert raksha_main.client_ip(request_with("10.0.0.2", forwarded)) == expected
    finally:
        settings.cache_clear()


def test_rate_keys_store_no_raw_identifiers(bank: Any) -> None:
    client, app, _ = bank
    fail_login(client, guest(client), "a")
    with app.state.session_factory() as db:
        keys = [row.id for row in db.scalars(select(RateWindow))]
        keys += [row.id for row in db.scalars(select(LoginFailure))]
    assert keys
    assert all("testclient" not in key and "login" not in key for key in keys)


def test_failed_logins_get_growing_capped_delay_without_lockout(bank: Any) -> None:
    client, app, _ = bank
    headers = guest(client)
    for _ in range(5):
        assert fail_login(client, headers).status_code == 401
    # Five failures are free; the next attempt waits 2**0 = 1 second.
    delayed = fail_login(client, headers)
    assert delayed.status_code == 429
    assert int(delayed.headers["Retry-After"]) == 1

    # Rejected attempts during the delay are not counted.
    with app.state.session_factory() as db:
        row = db.scalars(select(LoginFailure)).one()
        assert row.failures == 5
        row.last_failure = time.time() - 2  # the 1-second delay has elapsed
        db.commit()
    assert fail_login(client, headers).status_code == 401  # evaluated, now 6 failures
    second = fail_login(client, headers)
    assert second.status_code == 429
    assert int(second.headers["Retry-After"]) == 2  # growing

    with app.state.session_factory() as db:
        row = db.scalars(select(LoginFailure)).one()
        # Simulate many more failures: the delay is capped at 60 seconds.
        row.failures, row.last_failure = 40, time.time()
        db.commit()
    capped = fail_login(client, headers)
    assert capped.status_code == 429
    assert int(capped.headers["Retry-After"]) <= 60

    # Another user is unaffected.
    assert login(client, "b")


def test_delay_expires_and_success_resets_counter(bank: Any) -> None:
    client, app, _ = bank
    headers = guest(client)
    for _ in range(7):
        fail_login(client, headers)
    with app.state.session_factory() as db:
        row = db.scalars(select(LoginFailure)).one()
        row.last_failure = time.time() - 61  # the delay has elapsed
        db.commit()
    assert login(client, "a")
    with app.state.session_factory() as db:
        assert db.scalars(select(LoginFailure)).first() is None


def test_signup_is_limited_per_session(bank: Any) -> None:
    client, _, _ = bank
    headers = guest(client)
    statuses = []
    for index in range(3):
        result = client.post(
            "/api/signup",
            headers={**headers, "Idempotency-Key": f"signup-limit-{index}"},
            json={
                "username": f"limit{index}",
                "password": "test-password",
                "display_name": f"Limit {index}",
                "address": "1 Rue de Test",
                "phone": "+33100000000",
                "reference_iban": "NOT-AN-IBAN",  # rejected locally, after the limiter
            },
        )
        statuses.append(result.status_code)
    assert statuses[2] == 429
    assert 429 not in statuses[:2]


def test_guest_chat_limit_is_per_session(bank: Any, monkeypatch: Any) -> None:
    # Keep all 21 requests in one fixed minute even on a slow runner.
    clock = Mock()
    clock.time.return_value = int(time.time() // 60) * 60 + 59.9
    monkeypatch.setattr(raksha_main, "time", clock)
    client, _, _ = bank
    headers = guest(client)
    question = {"message": "How do I open an account?"}
    statuses = [
        client.post("/api/chat", headers=headers, json=question).status_code for _ in range(21)
    ]
    assert statuses == [200] * 20 + [429]
    limited_session = dict(client.cookies)
    # A different visitor session still gets through.
    client.cookies.clear()
    other = guest(client)
    assert client.post("/api/chat", headers=other, json=question).status_code == 200
    # The original visitor can chat again across the fixed-window boundary.
    client.cookies.clear()
    client.cookies.update(limited_session)
    clock.time.return_value += 0.2
    assert client.post("/api/chat", headers=headers, json=question).status_code == 200


def test_limits_can_be_disabled(bank: Any, monkeypatch: Any) -> None:
    client, _, _ = bank
    monkeypatch.setenv("RATE_LIMITS_ENABLED", "false")
    settings.cache_clear()
    headers = guest(client)
    for _ in range(10):
        assert fail_login(client, headers).status_code == 401


def test_attacker_cannot_hold_a_known_user_in_login_delay(bank: Any, monkeypatch: Any) -> None:
    """Pass 2 (#52): failures from one address must not delay the real user elsewhere."""
    client, app, _ = bank
    monkeypatch.setattr(settings(), "trusted_proxy_hops", 1)
    attacker = {**guest(client), "X-Forwarded-For": "203.0.113.66"}
    for _ in range(5):
        assert fail_login(client, attacker).status_code == 401
    with app.state.session_factory() as db:
        row = db.scalars(select(LoginFailure)).one()
        row.failures, row.last_failure = 40, time.time()  # a long-running guessing attack
        db.commit()
    blocked = fail_login(client, attacker)
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) <= 60

    # The legitimate user on another address signs in at once with the right password.
    data = client.get("/api/session").json()
    owner = {
        "Origin": ORIGIN,
        "X-CSRF-Token": data["csrf_token"],
        "X-Forwarded-For": "198.51.100.7",
    }
    result = client.post(
        "/api/login", headers=owner, json={"username": "a", "password": "test-password"}
    )
    assert result.status_code == 200

    # The attacker's delay survives the owner's success, and a correct guess still waits.
    attacker = {**guest(client), "X-Forwarded-For": "203.0.113.66"}  # shared cookie jar
    still = client.post(
        "/api/login", headers=attacker, json={"username": "a", "password": "test-password"}
    )
    assert still.status_code == 429


def test_rejected_signups_cannot_exhaust_the_global_bucket(bank: Any, monkeypatch: Any) -> None:
    """Pass 2 (#52): invalid signups from many addresses must not block a real signup."""
    client, _, fake = bank
    monkeypatch.setattr(settings(), "trusted_proxy_hops", 1)
    form = {
        "password": "test-password",
        "display_name": "Junk",
        "address": "1 Rue de Test",
        "phone": "+33100000000",
        "reference_iban": "NOT-AN-IBAN",
    }
    for index in range(35):  # one fresh session per address, below the per-IP limit
        client.cookies.clear()
        headers = {**guest(client), "X-Forwarded-For": f"203.0.113.{index}"}
        result = client.post(
            "/api/signup",
            headers={**headers, "Idempotency-Key": f"junk-{index}"},
            json={**form, "username": f"junk{index}"},
        )
        assert result.status_code == 422
    client.cookies.clear()
    headers = {**guest(client), "X-Forwarded-For": "198.51.100.7"}
    result = client.post(
        "/api/signup",
        headers={**headers, "Idempotency-Key": "checker"},
        json={**form, "username": "new", "reference_iban": test_bank.IBAN},
    )
    assert result.status_code == 200
    assert sum(path == "/v1/signup" for _, path, _ in fake.requests) == 1


def test_malformed_content_length_is_refused_not_crashed(bank: Any) -> None:
    """Pass 2 (#52): a non-numeric Content-Length returns 413 instead of a 500."""
    client, _, _ = bank
    headers = {**guest(client), "Content-Length": "abc", "Content-Type": "application/json"}
    result = client.post("/api/logout", headers=headers, content=b"{}")
    assert result.status_code == 413
    assert login(client, "a")


def test_one_account_cannot_monopolize_authenticated_routes(bank: Any, monkeypatch: Any) -> None:
    # P2-05: per-actor bucket; another account is unaffected.
    clock = Mock()
    clock.time.return_value = int(time.time() // 60) * 60 + 59.9
    monkeypatch.setattr(raksha_main, "time", clock)
    monkeypatch.setattr(raksha_main, "ACTOR_REQUESTS_PER_MINUTE", 3)
    client, _, _ = bank
    headers = login(client, "a")
    statuses = [client.get("/api/account", headers=headers).status_code for _ in range(4)]
    assert statuses == [200, 200, 200, 429]
    client.cookies.clear()
    other = login(client, "b")
    assert client.get("/api/account", headers=other).status_code == 200


def test_sweep_purges_expired_sessions_and_login_delays(bank: Any) -> None:
    # P2-07: cookieless requests cannot grow tables without bound.
    from raksha.db import BrowserSession

    client, app, _ = bank
    with app.state.session_factory() as db:
        db.add(BrowserSession(id="old", csrf="x", expires=time.time() - 1, messages=[]))
        db.add(BrowserSession(id="live", csrf="x", expires=time.time() + 600, messages=[]))
        db.add(LoginFailure(id="stale", failures=1, expires=time.time() - 1))
        db.commit()
    app.state.monitor.scan(app.state.session_factory)
    with app.state.session_factory() as db:
        assert db.get(BrowserSession, "old") is None
        assert db.get(BrowserSession, "live") is not None
        assert db.get(LoginFailure, "stale") is None


def test_many_new_users_sign_up_from_the_same_ip(bank: Any, monkeypatch: Any) -> None:
    """New users behind one shared NAT address (the venue) can all sign up.

    Each real new user arrives in their own browser session but from the same public
    IP. The generous per-IP ceiling lets them all through, while the per-session and
    global caps still bound abuse. Every account is created in the master bank with a
    balance of 0, as the spec requires (check #13).
    """
    client, _, fake = bank
    monkeypatch.setattr(settings(), "trusted_proxy_hops", 1)
    shared_ip = "198.51.100.42"  # one NAT address for everyone at the venue

    created = []
    for index in range(10):  # well above the old per-IP limit of 5
        client.cookies.clear()  # a different person = a fresh browser session
        headers = {**guest(client), "X-Forwarded-For": shared_ip}
        result = client.post(
            "/api/signup",
            headers={**headers, "Idempotency-Key": f"newuser-{index}"},
            json={
                "username": f"newuser{index}",
                "password": "test-password",
                "display_name": f"New User {index}",
                "address": "1 Rue de Test",
                "phone": "+33100000000",
                "reference_iban": test_bank.IBAN,  # a valid reference IBAN, sent as typed
            },
        )
        assert result.status_code == 200, result.text
        assert "token" not in result.text  # the master-bank token never reaches the browser
        created.append(f"newuser{index}")

    # All ten reached the master bank and each starts at 0 EUR.
    signups = sum(path == "/v1/signup" for _, path, _ in fake.requests)
    assert signups == 10
    assert all(fake.balances["new-" + name] == 0 for name in created)

    # Each new user can log in immediately after signing up.
    client.cookies.clear()
    assert login(client, "newuser0")


def test_pdf_preview_is_limited_per_account(bank: Any, monkeypatch: Any) -> None:
    # P2-06: one preview slot per process; an account gets 3 per minute.
    from unittest.mock import patch

    from raksha import pdf

    clock = Mock()
    clock.time.return_value = int(time.time() // 60) * 60 + 59.9
    monkeypatch.setattr(raksha_main, "time", clock)
    client, _, _ = bank
    headers = login(client, "a")
    with patch.object(pdf, "preview", return_value="text"):
        statuses = [
            client.post(
                "/api/documents/pdf-preview", headers=headers, json={"encoded": "QQ=="}
            ).status_code
            for _ in range(4)
        ]
    assert statuses == [200, 200, 200, 429]
