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


@pytest.mark.parametrize("status", [401, 402, 403, 429])
def test_provider_pause_is_shared_and_operator_reset_is_explicit(provider, monkeypatch, status):
    (_, app, _), select, post = provider
    select()
    monkeypatch.setenv("MISTRAL_BUDGET_EUR", "1")
    settings.cache_clear()
    post.return_value = httpx.Response(
        status, request=httpx.Request("POST", "https://mock.invalid")
    )
    with app.state.session_factory() as db, pytest.raises(BankError, match="chat_unavailable"):
        classify(db, "hello", "visitor")
    post.return_value = reply('{"action":"general"}')
    with app.state.session_factory() as db:
        with pytest.raises(BankError) as err:
            classify(db, "hello", "visitor")
        assert err.value.code == "chat_paused"
        post.assert_called_once()
        assert db.get(Meter, 1).calls == 1
        monkeypatch.setenv("CHAT_BREAKER_EPOCH", "1")
        settings.cache_clear()
        assert classify(db, "hello", "visitor").action == "general"
        assert db.get(Meter, 1).calls == 2


@pytest.mark.parametrize(
    "content", ['{"action":"transfer","action":"invoice"}', " " * 4100 + '{"action":"transfer"}']
)
def test_ambiguous_or_oversized_classifier_output_is_rejected(provider, content):
    (_, app, _), select, post = provider
    select()
    post.return_value = reply(content)
    with app.state.session_factory() as db, pytest.raises(BankError) as err:
        classify(db, "hello", "visitor")
    assert err.value.code == "chat_format"


def test_quota_is_shared_across_user_sessions_and_guest_pool(provider, monkeypatch):
    from raksha import model_guard

    (_, app, _), select, post = provider
    select()
    monkeypatch.setenv("MISTRAL_BUDGET_EUR", "1")
    monkeypatch.setenv("CHAT_DAILY_CALLS", "1")
    monkeypatch.setenv("CHAT_GUEST_POOL_CALLS", "2")
    settings.cache_clear()
    post.return_value = reply('{"action":"general"}')
    for actor, session, allowed in [
        ("client1", "s1", True),
        ("client1", "s2", False),
        (None, "s3", True),
        (None, "s3", False),
        (None, "s4", True),
        (None, "s5", False),
        ("client2", "s6", True),
    ]:
        with app.state.session_factory() as db:
            model_guard.identify(db, actor, session)
            if allowed:
                classify(db, "hello", "visitor")
            else:
                with pytest.raises(BankError) as err:
                    classify(db, "hello", "visitor")
                assert err.value.code == "chat_budget"
    assert post.call_count == 4
    with app.state.session_factory() as db:
        assert db.get(Meter, 1).calls == 4


def test_astra_json_and_reservation(provider):
    (_, app, _), select, post = provider
    cfg = select()
    cfg.openrouter_model = "openai/gpt-6.3-astra"
    cfg.mistral_budget_eur = 0.1
    post.return_value = reply('{"action":"balance"}')
    with app.state.session_factory() as db:
        assert classify(db, "Balance?", "visitor").action == "balance"
        assert db.get(Meter, 1).reserved_eur == 0.1
        with pytest.raises(BankError, match="chat_budget"):
            classify(db, "Balance?", "visitor")
    post.assert_called_once()
    body = post.call_args.kwargs["json"]
    assert body["provider"] == {
        "only": ["openai"],
        "data_collection": "deny",
        "allow_fallbacks": False,
        "zdr": True,
        "require_parameters": True,
    }
    assert body["response_format"] == {"type": "json_object"}
    assert "temperature" not in body


def test_classifier_timeout_returns_help_once(provider):
    (client, _, ledger), select, post = provider
    select()
    post.side_effect = TimeoutError
    response = client.post(
        "/api/chat", headers=login(client), json={"message": "What are some budgeting ideas?"}
    )
    post.assert_called_once()
    assert response.status_code == 200 and "balance" in response.json()["message"]
    assert "confirmation" not in response.json() and not ledger.booked
