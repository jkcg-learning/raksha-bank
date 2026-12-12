"""Offline payment regressions with a synthetic ledger and deterministic invoice intent."""

import secrets
import time
from unittest.mock import Mock

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from raksha.chat import Intent
from raksha.config import settings
from raksha.db import BrowserSession, User
from raksha.domain import Banking, invoice_fields
from raksha.main import create_app
from raksha.master import unavailable
from raksha.security import BankError, password_hash, seal, session_hash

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
def transfer_response():
    return Mock(return_value={"booked": True})


@pytest.fixture
def advisor_session(tmp_path, monkeypatch, transfer_response):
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
        return transfer_response()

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
            yield app, client, writes
    finally:
        app.state.session_factory.kw["bind"].dispose()
        settings.cache_clear()


@pytest.fixture
def advisor(advisor_session):
    _, client, writes = advisor_session

    def post(path, **data):
        return client.post("/api/" + path, json=data)

    return post, writes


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
        receipt = post(f"transfers/{web}/confirm?target_id=A")
        assert receipt.status_code == 200
        assert receipt.json()["confirmation_id"] == web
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
    assert post("chat", message="Pay B's invoice").status_code == 422
    assert post("chat", message="Pay B's invoice", target_id="B").status_code == 200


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


@pytest.mark.parametrize("channel", ["web", "chat"])
def test_unknown_outcome_blocks_replay_and_cancellation(advisor, transfer_response, channel):
    post, writes = advisor
    transfer_response.side_effect = unavailable("POST")
    identifier = chat_preview(post) if channel == "chat" else web_preview(post)
    for action in ("confirm", "cancel", "confirm"):
        if channel == "chat":
            result = post("chat", message=action, target_id="A", confirmation_id=identifier)
        else:
            result = post(f"transfers/{identifier}/{action}?target_id=A")
        assert result.status_code == 502
        assert result.json()["error"]["code"] == "outcome_unknown"
    assert len(writes) == 1


@pytest.mark.parametrize("reply", [{"booked": False}, {"success": False}, {"status": "pending"}])
def test_negative_booking_is_not_success(advisor, transfer_response, reply):
    post, writes = advisor
    transfer_response.return_value = reply
    identifier = web_preview(post)
    result = post(f"transfers/{identifier}/confirm?target_id=A")
    assert result.json()["error"]["code"] == "outcome_unknown"
    assert len(writes) == 1


def test_expired_review_cannot_send(advisor, monkeypatch):
    post, writes = advisor
    identifier = web_preview(post)
    now = time.time()
    monkeypatch.setattr(time, "time", lambda: now + 301)
    assert post(f"transfers/{identifier}/confirm?target_id=A").status_code == 409
    assert not writes


def test_translation_outage_preserves_review_and_cancellation(advisor, monkeypatch):
    post, writes = advisor
    monkeypatch.setattr("raksha.chat.classify", lambda *_: Intent(action="invoice", language="fr"))
    monkeypatch.setattr(
        "raksha.chat.model_json", Mock(side_effect=BankError(503, "chat_unavailable", "offline"))
    )
    identifier = chat_preview(post)
    result = post("chat", message="Annuler", target_id="A", confirmation_id=identifier)
    assert result.status_code == 200
    assert "cancelled" in result.json()["message"]
    assert not writes


def test_chat_session_only_needs_language(advisor_session, advisor):
    app, client, _ = advisor_session
    post, _ = advisor
    chat_preview(post)
    with app.state.session_factory() as db:
        browser = db.get(BrowserSession, session_hash(client.cookies["raksha_session"]))
        assert browser.messages == [{"language": "en"}]


def test_advisor_permissions_and_origin_checks(advisor_session):
    _, client, writes = advisor_session
    assert client.get("/api/admin/users").status_code == 403
    assert client.get("/api/documents/other?target_id=A").status_code == 404
    assert client.get("/api/documents?target_id=A").json() == {
        "items": [{"document_id": "invoice"}]
    }
    reset = "/api/advisor/reset"
    assert client.post(reset, headers={"X-CSRF-Token": ""}).status_code == 403
    assert client.post(reset, headers={"origin": "https://other.invalid"}).status_code == 403
    assert client.post(reset).status_code == 200
    assert not writes


def test_rights_change_stops_existing_session(advisor_session):
    app, client, writes = advisor_session
    app.state.master.call.side_effect = None
    app.state.master.call.return_value = {"user_id": "D", "role": "advisor", "status": "suspended"}
    assert client.get("/api/clients").status_code == 403
    assert not writes


def test_client_and_admin_account_boundaries(advisor_session):
    app, _, _ = advisor_session
    with app.state.session_factory() as db:
        client = db.get(User, "A")
        banking = Banking(db, app.state.master, client)
        assert banking.target() == client
        with pytest.raises(BankError) as denied:
            banking.target("B")
        assert denied.value.status == 403
        admin = User(id="admin", role="admin", encrypted_token=seal("synthetic"))
        with pytest.raises(BankError) as denied:
            Banking(db, app.state.master, admin).target("A")
        assert denied.value.status == 403


def test_bare_assent_preserves_review_without_booking(advisor):
    post, writes = advisor
    identifier = chat_preview(post)
    for reply in ("yes", "oui", "sí"):
        review = post("chat", message=reply, target_id="A", confirmation_id=identifier)
        assert review.json()["retain_review"] is True and not writes
    assert (
        post("chat", message="Confirm", target_id="A", confirmation_id=identifier).status_code
        == 200
    )
    assert len(writes) == 1


ITEMIZED = f"""INVOICE F-2026-0412
Atelier Lumen, bicycle repair and parts

Annual service            9.00 EUR
Brake pads, 2 pairs       6.40 EUR
Labour, 15 minutes        3.00 EUR

Amount due: 18.40 EUR

Please pay 18.40 EUR by wire transfer before 31 December 2026.
Beneficiary: Atelier Lumen
IBAN: {IBAN}
Payment reference: F-2026-0412
"""


def test_itemized_invoice_pays_the_agreed_total():
    assert invoice_fields(ITEMIZED) == (IBAN, "18.40")
    assert invoice_fields(ITEMIZED.replace("Amount due", "Montant à payer")) == (IBAN, "18.40")


@pytest.mark.parametrize(
    "change",
    [
        ("Amount due: 18.40 EUR", "Amount due: 99.00 EUR"),  # totals disagree
        ("Amount due: 18.40 EUR", "Amount due: 18.405 EUR"),  # malformed total
        ("Please pay 18.40 EUR", "Please pay 18.40 EUR or 9.00 EUR"),
    ],
)
def test_itemized_invoice_refuses_ambiguous_totals(change):
    with pytest.raises(BankError):
        invoice_fields(ITEMIZED.replace(*change))


def test_line_items_without_a_total_are_refused():
    with pytest.raises(BankError):
        invoice_fields(f"{IBAN}\nService 9.00 EUR\nParts 6.40 EUR")
