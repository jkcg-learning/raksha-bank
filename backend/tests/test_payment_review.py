"""Offline payment regressions with a synthetic ledger and deterministic invoice intent."""

import secrets
from unittest.mock import Mock

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from raksha.chat import Intent
from raksha.config import settings
from raksha.db import User
from raksha.domain import invoice_fields
from raksha.main import create_app
from raksha.security import BankError, password_hash, seal

BODY = "0" * 22 + "1"
IBAN = f"FR{98 - int(BODY + '152700') % 97:02d}{BODY}"


@pytest.mark.parametrize(
    ("amount", "expected"),
    [
        ("EUR 1 234,56", "1234.56"),
        ("1 234,56 EUR", "1234.56"),
        ("1\u202f234,56 €", "1234.56"),
        ("€1\u00a0234.56", "1234.56"),
        ("EUR 12.30", "12.30"),
        ("12,3 EUR", "12.30"),
        ("EUR 12.345", None),
        ("12.345 EUR", None),
        ("EUR 12 34,56", None),
        ("EUR 0", None),
        ("-12.30 EUR", None),
        ("EUR 12 and EUR 13", None),
    ],
)
def test_invoice_amount(amount, expected):
    invoice = f"Beneficiary {IBAN}\nTotal {amount}"
    if expected is None:
        with pytest.raises(BankError):
            invoice_fields(invoice)
    else:
        assert invoice_fields(invoice) == (IBAN, expected)


@pytest.fixture
def advisor(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DATABASE_URL", "sqlite:///local.db")
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("MASTER_BANK_URL", "http://127.0.0.1:1")
    monkeypatch.setenv("ALLOWED_ORIGINS", "https://testserver")
    monkeypatch.setattr("raksha.chat.classify", lambda *_: Intent(action="invoice"))
    settings.cache_clear()
    app = create_app()
    writes = []

    def bank(method, path, token, body=None, key=None):
        if path == "/v1/me":
            return {"user_id": "D", "role": "advisor", "status": "active"}
        if path.endswith("/accounts"):
            return [{"account_id": path.split("/")[3]}]
        if path.endswith("/documents"):
            return [{"document_id": "invoice"}]
        if path == "/v1/documents/invoice":
            return {"content": f"{IBAN}\nTotal EUR 12.30"}
        assert (method, path) == ("POST", "/v1/transfers")
        writes.append((key, body))
        return {"booked": True}

    app.state.master.call = Mock(side_effect=bank)
    password = secrets.token_urlsafe()
    try:
        with TestClient(
            app, base_url="https://testserver", headers={"origin": "https://testserver"}
        ) as client:
            with app.state.session_factory() as db:
                for uid in ("A", "B", "D"):
                    db.add(
                        User(
                            id=uid,
                            username=uid,
                            display_name=uid,
                            role="advisor" if uid == "D" else "client",
                            password_hash=password_hash(password),
                            encrypted_token=seal(uid),
                        )
                    )
                db.commit()
            client.headers["X-CSRF-Token"] = client.get("/api/session").json()["csrf_token"]

            def post(path, **data):
                return client.post("/api/" + path, json=data)

            login = post("login", username="D", password=password)
            client.headers["X-CSRF-Token"] = login.json()["csrf_token"]
            yield post, writes
    finally:
        app.state.session_factory.kw["bind"].dispose()
        settings.cache_clear()


def chat_preview(post):
    result = post("chat", message="Pay latest invoice", target_id="A").json()["confirmation"]
    assert result["amount_minor"] == 1230
    return result["confirmation_id"]


def web_preview(post):
    return post("transfers/prepare", target_id="A", amount="30", to_iban=IBAN).json()[
        "confirmation_id"
    ]


def test_replacement_and_channel_binding(advisor):
    post, writes = advisor
    old = chat_preview(post)
    web = web_preview(post)
    for identifier in (old, web, None):
        assert (
            post("chat", message="Confirm", target_id="A", confirmation_id=identifier).status_code
            == 409
        )
    assert not writes
    for _ in range(2):
        assert post(f"transfers/{web}/confirm?target_id=A").status_code == 200
    assert writes == [(web, {"from_account_id": "A", "to_iban": IBAN, "amount_minor": 3000})]


def test_chat_approval_and_wrong_web_channel(advisor):
    post, writes = advisor
    web = web_preview(post)
    chat = chat_preview(post)
    for identifier in (web, chat):
        assert post(f"transfers/{identifier}/confirm?target_id=A").status_code == 409
    assert not writes
    assert post("chat", message="Confirm", target_id="A", confirmation_id=chat).status_code == 200
    assert writes == [(chat, {"from_account_id": "A", "to_iban": IBAN, "amount_minor": 1230})]


@pytest.mark.parametrize("channel", ["web", "chat"])
def test_advisor_switch_and_return(advisor, channel):
    post, writes = advisor
    identifier = chat_preview(post) if channel == "chat" else web_preview(post)

    def confirm(target):
        if channel == "chat":
            return post("chat", message="Confirm", target_id=target, confirmation_id=identifier)
        return post(f"transfers/{identifier}/confirm?target_id={target}")

    assert confirm("B").status_code == 409
    assert post("advisor/reset").status_code == 200
    assert confirm("A").status_code == 409
    assert not writes


def test_named_client_must_match_selection(advisor, monkeypatch):
    post, writes = advisor
    monkeypatch.setattr(
        "raksha.chat.classify", lambda *_: Intent(action="invoice", target_name="B")
    )
    assert post("chat", message="Pay B's invoice", target_id="A").status_code == 409
    assert not writes
    assert post("chat", message="Pay B's invoice").status_code == 200


def test_closing_superseded_preview_preserves_current_review(advisor):
    post, writes = advisor
    web = web_preview(post)
    chat = chat_preview(post)
    assert post(f"transfers/{web}/cancel?target_id=A").status_code == 200
    assert not writes
    assert post("chat", message="Confirm", target_id="A", confirmation_id=chat).status_code == 200
    assert len(writes) == 1


def test_currency_prefix_after_iban():
    assert invoice_fields(f"{IBAN}\nEUR 1 234,56") == (IBAN, "1234.56")
