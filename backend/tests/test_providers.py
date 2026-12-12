import json
from unittest.mock import patch

import httpx
import pytest
from pydantic import ValidationError
from test_bank import bank, login  # noqa: F401

from raksha.chat import classify
from raksha.config import settings
from raksha.db import Meter
from raksha.security import BankError


@pytest.fixture
def provider(monkeypatch, bank):  # noqa: F811
    def select(name="openrouter", key="router-test"):
        monkeypatch.setenv("LLM_PROVIDER", name)
        monkeypatch.setenv("OPENROUTER_API_KEY", key)
        monkeypatch.setenv("OPENROUTER_MODEL", "example/structured")
        monkeypatch.setenv("OPENROUTER_ENDPOINT", "https://openrouter.ai/api/test")
        monkeypatch.setenv("MISTRAL_API_KEY", "direct-test")
        monkeypatch.setenv("MISTRAL_BUDGET_EUR", "0.005")
        settings.cache_clear()
        return settings()

    with patch("raksha.chat.httpx.post") as post:
        yield bank, select, post


def reply(content):
    return httpx.Response(
        200,
        request=httpx.Request("POST", "https://mock.invalid"),
        json={"choices": [{"message": {"content": content}}]},
    )


@pytest.mark.parametrize("name", ["mistral", "openrouter"])
def test_provider_contract_and_shared_limit(provider, name):
    (_, app, _), select, post = provider
    select(name)
    post.return_value = reply('{"action":"balance"}')
    with app.state.session_factory() as db:
        assert classify(db, "Balance?", "visitor").action == "balance"
        url = post.call_args.args[0]
        args = post.call_args.kwargs
        body = args["json"]
        assert not args["follow_redirects"]
        assert body["response_format"] == {"type": "json_object"}
        assert "router-test" not in json.dumps(body) and "direct-test" not in json.dumps(body)
        if name == "openrouter":
            assert url == "https://openrouter.ai/api/test"
            assert args["headers"]["Authorization"] == "Bearer router-test"
            assert body["model"] == "example/structured"
            assert body["provider"] == dict(
                only=["mistral"],
                data_collection="deny",
                zdr=True,
                require_parameters=True,
                allow_fallbacks=False,
            )
        else:
            assert url == "https://api.mistral.ai/v1/chat/completions"
            assert args["headers"]["Authorization"] == "Bearer direct-test"
            assert "provider" not in body
        select("mistral" if name == "openrouter" else "openrouter")
        with pytest.raises(BankError) as err:
            classify(db, "Balance?", "visitor")
        assert err.value.code == "chat_budget"
        post.assert_called_once()


@pytest.mark.parametrize(
    "content", ["[]", "invalid", '{"action":"confirm"}', '{"action":"balance","role":"admin"}']
)
def test_untrusted_output(provider, content):
    (client, _, ledger), select, post = provider
    select()
    post.return_value = reply(content)
    res = client.post("/api/chat", headers=login(client), json={"message": "Pay my invoice"})
    assert res.status_code == 503 and not ledger.booked
    post.assert_called_once()


def test_no_fallback(provider):
    (_, app, _), select, post = provider
    select(key="")
    with app.state.session_factory() as db:
        with pytest.raises(BankError) as err:
            classify(db, "Balance?", "visitor")
        assert err.value.code == "chat_unconfigured"
        post.assert_not_called()
        assert db.get(Meter, 1).calls == 0
        select()
        post.side_effect = httpx.ReadTimeout("mock")
        with pytest.raises(BankError) as err:
            classify(db, "Balance?", "visitor")
        assert err.value.code == "chat_unavailable"
        assert db.get(Meter, 1).calls == 1
        post.assert_called_once()


def test_review_required(provider):
    (client, _, ledger), select, post = provider
    select()
    post.return_value = reply('{"action":"invoice"}')
    headers = login(client)
    res = client.post("/api/chat", headers=headers, json={"message": "Pay my invoice"})
    assert res.json()["confirmation"]["amount_minor"] == 1840 and not ledger.booked
    res = client.post(
        "/api/chat",
        headers=headers,
        json={
            "message": "Confirm",
            "confirmation_id": res.json()["confirmation"]["confirmation_id"],
        },
    )
    assert res.status_code == 200 and len(ledger.booked) == 1
    post.assert_called_once()


def test_endpoint_binding(provider, monkeypatch):
    _, select, post = provider
    select()
    monkeypatch.setenv("OPENROUTER_ENDPOINT", "https://api.mistral.ai/v1/chat/completions")
    settings.cache_clear()
    with pytest.raises(ValidationError):
        settings()
    post.assert_not_called()


def test_router_session_and_guest_boundary(monkeypatch, request):
    monkeypatch.setenv("LLM_PROVIDER", "openrouter")
    monkeypatch.setenv("OPENROUTER_API_KEY", "synthetic-router-only")
    client, _, ledger = request.getfixturevalue("bank")
    session = client.get("/api/session")
    assert session.json()["chat_available"] is True
    assert "synthetic-router-only" not in session.text
    with patch("raksha.chat.httpx.post", return_value=reply('{"action":"balance"}')) as post:
        result = client.post(
            "/api/chat",
            headers={
                "Origin": "http://localhost:5173",
                "X-CSRF-Token": session.json()["csrf_token"],
            },
            json={"message": "My balance?"},
        )
    assert post.call_args.args[0] == "https://openrouter.ai/api/v1/chat/completions"
    assert post.call_args.kwargs["json"]["model"] == "mistralai/mistral-small-2603"
    assert "log in" in result.json()["message"].lower()
    assert not ledger.requests
