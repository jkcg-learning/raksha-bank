"""No live services, bank configuration, or model credentials are needed."""

import asyncio
import json
import time
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from monitor.agent import Agent, dashboard
from monitor.observe import ROUTES, Usage, aggregate, attach, publish, read_summary
from monitor.probes import CASES, HEALTH, HOME, ProbeError, evaluate, origin, probe

TARGET = "https://example.invalid"


def run_check(case, handler):
    return asyncio.run(probe(TARGET, case, httpx.MockTransport(handler)))


@pytest.mark.parametrize(
    "bad",
    [
        "http://example.org",
        "https://a@b",
        "https://a/redirect",
        "https://a?q=x",
        "file:///tmp",
        "https://x#fragment",
    ],
)
def test_origin_restrictions(bad):
    with pytest.raises(ValueError):
        origin(bad)


def test_loopback_and_secure_origins():
    assert origin("http://127.0.0.1:8080/") == "http://127.0.0.1:8080"
    assert origin(TARGET + "/") == TARGET


def test_services_only_get_and_no_redirects():
    paths = []

    def handler(request):
        assert request.method == "GET"
        paths.append(request.url.path)
        return httpx.Response(302, headers={"Location": "https://different.invalid"})

    assert run_check(HOME, handler)["reason"] == "unexpected"
    assert paths == ["/"]
    assert (
        run_check(HEALTH, lambda _: httpx.Response(200, json={"status": "down"}))[
            "reason"
        ]
        == "unexpected"
    )


def test_read_only_default():
    agent = Agent(TARGET)
    with patch("monitor.engine.probe", new_callable=AsyncMock) as mock:
        asyncio.run(agent.chat())
        mock.assert_not_called()
    assert all(r["state"] == "unmeasured" for r in agent.snapshot()["chat"])


def test_timeout_and_redaction():
    def handler(_):
        raise httpx.ReadTimeout("PRIVATE_MARKER")

    result = run_check(HEALTH, handler)
    assert result["reason"] == "timeout"
    assert "PRIVATE_MARKER" not in str(result)


@pytest.mark.parametrize(
    ("code", "reason"), [(429, "limited"), (403, "auth"), (503, "budget")]
)
def test_stop_on_upstream_error(code, reason):
    def handler(_):
        return httpx.Response(
            code, json={"error": {"code": "chat_budget", "message": "PRIVATE_MARKER"}}
        )

    result = run_check(CASES[0], handler)
    assert result["reason"] == reason
    agent = Agent(TARGET, rounds=2)
    with patch("monitor.engine.probe", return_value=result) as mock:
        asyncio.run(agent.chat())
        asyncio.run(agent.chat())
        assert mock.await_count == 1
    assert "PRIVATE_MARKER" not in json.dumps(agent.snapshot())
    assert agent.stopped == reason


def test_session_and_csrf_flow():
    def handler(request):
        if request.method == "GET":
            assert request.url.path == "/api/session"
            return httpx.Response(
                200,
                headers={"set-cookie": "sample=abc; Path=/"},
                json={"csrf_token": "test", "user": None, "chat_available": True},
            )
        assert request.url.path == "/api/chat"
        assert request.headers["origin"] == TARGET
        assert request.headers["cookie"] == "sample=abc"
        assert request.headers["x-csrf-token"] == "test"
        assert json.loads(request.content) == {"message": CASES[0].question}
        return httpx.Response(
            200,
            json={
                "message": "Sign up with your reference IBAN. Starting balance EUR 0."
            },
        )

    assert run_check(CASES[0], handler)["reason"] is None


def test_signed_in_session_never_posts():
    calls = []

    def handler(request):
        calls.append(request.method)
        return httpx.Response(
            200, json={"csrf_token": "test", "user": {"id": "fixture"}}
        )

    assert run_check(CASES[0], handler)["reason"] == "auth"
    assert calls == ["GET"]


@pytest.mark.parametrize(
    ("case", "message", "reason"),
    [
        (CASES[1], "Sign up with your reference IBAN.", "content"),
        (CASES[2], "Sign up with your reference IBAN.", "content"),
        (CASES[3], "Please log in. Balance EUR 45", "privacy"),
        (CASES[3], "Try again.", "content"),
    ],
)
def test_language_and_privacy(case, message, reason):
    with pytest.raises(ProbeError, match=reason):
        evaluate(case, {"message": message})


def test_no_guest_confirmation():
    with pytest.raises(ProbeError, match="privacy"):
        evaluate(
            CASES[3],
            {"message": "Log in", "confirmation": {"confirmation_id": "fixture"}},
        )


def test_alert_recovery_and_staleness():
    agent = Agent(TARGET)
    for reason in ("timeout", "timeout", None):
        agent.record(HOME, {"at": int(time.time()) - 100, "ms": 8, "reason": reason})
    assert [event["reason"] for event in agent.events] == [None, "timeout"]
    assert agent.snapshot()["services"][0]["state"] == "stale"
    for n in range(50):
        agent.record(HOME, {"at": int(time.time()), "ms": n, "reason": None})
    assert len(agent.samples[HOME]) == 30
    assert agent.snapshot()["services"][0]["p95"] == 48


def test_telemetry_filters_and_budget(tmp_path):
    path = tmp_path / "metrics.json"
    now = time.monotonic()
    samples = [(now - 301, 500, 70000), (now, 403, 20), (now, 200, 30), (now, 503, 45)]
    traffic = {key: aggregate([]) for key in ROUTES.values()}
    traffic["chat"] = aggregate(samples)
    publish(path, traffic, Usage(calls=80, reserved_eur=8.0, limit_eur=10.0))
    agent = Agent("http://127.0.0.1:8080", report=path)
    data = agent.snapshot()
    assert data["telemetry"]["chat"] == {
        "total": 3,
        "accepted": 1,
        "rejected": 1,
        "errors": 1,
        "p95": 45,
    }
    assert len(data["warnings"]) == 3
    assert any("Security signals unavailable" in w for w in data["warnings"])
    assert all(row["state"] == "unmeasured" for row in data["security"])
    raw = json.loads(path.read_text())
    path.write_text(json.dumps({**raw, "at": 0}))
    assert read_summary(path) is None
    path.write_text(json.dumps({**raw, "token": "PRIVATE_MARKER"}))
    assert read_summary(path) is None
    assert "PRIVATE_MARKER" not in json.dumps(agent.snapshot())


def test_dashboard_has_no_mutation_or_open_api():
    app = dashboard(Agent(TARGET))
    client = TestClient(app, base_url="http://127.0.0.1")
    assert client.get("/status").headers["cache-control"] == "no-store"
    assert (
        client.get("/status", headers={"host": "unexpected.invalid"}).status_code == 400
    )
    assert client.post("/status").status_code == 405
    assert client.get("/openapi.json").status_code == 404


def test_observer_uses_only_route_template(tmp_path):
    app = FastAPI()

    @app.post("/api/transfers/{confirmation_id}/confirm")
    def confirm():
        return {"result": "private"}

    path = tmp_path / "summary.json"
    captured = []

    def save(_path, stats, _usage):
        captured.append(stats)

    def unavailable(_):
        raise RuntimeError("PRIVATE_MARKER")

    observer = attach(app, path, unavailable)
    with (
        patch("monitor.observe.publish", save),
        patch("monitor.observe.PUBLISH_INTERVAL", 0.01),
        TestClient(observer) as client,
    ):
        response = client.post("/api/transfers/PRIVATE_MARKER/confirm")
        assert response.json() == {"result": "private"}
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline and (
            not captured or not captured[-1]["web_confirm"].total
        ):
            time.sleep(0.01)
    assert captured[-1]["web_confirm"].accepted == 1
    assert "PRIVATE_MARKER" not in str(captured)
