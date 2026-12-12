"""Only time-limited, aggregate projections may leave the team viewer."""

import hashlib
import secrets
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from monitor import team
from monitor.cloud import bank_id
from monitor.pool import Pool
from monitor.security import RULES
from monitor.test_cloud import BANK, frame


@pytest.fixture
def access(monkeypatch):
    now = int(time.time())
    link = secrets.token_urlsafe(32)
    digest = hashlib.sha256(link.encode()).hexdigest()
    monkeypatch.setenv("MONITOR_BANK_ORIGIN", BANK)
    monkeypatch.setenv("MONITOR_TEAM_GRANT", f"{now}:{digest}")
    monkeypatch.setenv("MONITOR_COLLECTOR_URL", "https://internal.invalid")
    monkeypatch.setenv("MONITOR_READ_TOKEN", secrets.token_urlsafe(32))
    return {"Authorization": "Bearer " + link}, now


def test_access_and_expiry(access, monkeypatch):
    headers, issued = access
    client = TestClient(team.create_team())
    assert client.get("/healthz").text == "ok"
    for path in ("/", "/team.js", "/team.css"):
        r = client.get(path)
        assert r.status_code == 200 and "no-store" in r.headers["cache-control"]
        assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
        assert headers["Authorization"] not in r.text
    for path in ("/status", "/v1/snapshots", "/docs", "/openapi.json", "/team.py"):
        assert client.get(path, headers=headers).status_code == 404
    assert client.post("/overview", headers=headers).status_code == 405
    for auth in (
        {},
        {"Authorization": "Bearer " + "x" * 43},
        list(headers.items()) * 2,
    ):
        r = client.get("/overview", headers=auth)
        assert r.status_code == 403 and not r.content
    assert client.get("/overview", headers=headers).json()["summary"] is None
    with patch("monitor.team.time.time", return_value=issued + team.DAY):
        r = client.get("/overview", headers=headers)
        assert r.status_code == 410 and not r.content
    monkeypatch.delenv("MONITOR_TEAM_GRANT")
    assert (
        TestClient(team.create_team()).get("/overview", headers=headers).status_code
        == 403
    )


def test_shared_totals_and_loss(access, monkeypatch):
    headers, _ = access
    pool = Pool(bank_id(BANK), 1)
    assert pool.put(frame("a", [10, 20, 30], 401, at=int(time.time())))
    state = "online"
    feed = SimpleNamespace(view=pool.view(), state=lambda: state, poll=AsyncMock())
    check = AsyncMock(return_value={"ms": 1, "at": int(time.time()), "reason": None})
    monkeypatch.setattr(team, "CloudFeed", lambda _: feed)
    monkeypatch.setattr(team, "probe", check)
    with TestClient(team.create_team()) as client:
        for _ in range(2):
            r = client.get("/overview", headers=headers)
            data = r.json()["summary"]
            assert data["requests"] == 3 and data["reporting"] == 1
            assert len(data["signals"]) == len(RULES) == 21
            assert all(
                key not in r.text
                for key in [
                    "aaaaaaaaaaaaaaaa",
                    "internal.invalid",
                    "entries",
                    "spans",
                    "trace",
                    "usage",
                    "token",
                    headers["Authorization"],
                ]
            )
            assert set(data) == {
                "at",
                "reporting",
                "expected",
                "requests",
                "errors",
                "p95",
                "capped",
                "signals",
                "traffic",
            }
            assert set(data["signals"][0]) == {
                "id",
                "name",
                "state",
                "description",
                "count",
            }
        assert check.await_count == 2 and feed.poll.await_count == 1
        assert all(
            item["state"] != "ok"
            for item in team.project_view(feed.view, True)["signals"]
        )
        for state in ("offline", "invalid", "stale", "unauthorized"):
            assert client.get("/overview", headers=headers).json()["summary"] is None


def detailed_access(monkeypatch, issued):
    code = secrets.token_urlsafe(32)
    digest = hashlib.sha256(code.encode()).hexdigest()
    monkeypatch.setenv("MONITOR_OPERATIONS_GRANT", f"{issued}:{digest}")
    return {"Authorization": "Bearer " + code}


def test_operations_is_separate_and_expires(access, monkeypatch):
    summary, issued = access
    detail = detailed_access(monkeypatch, issued)
    client = TestClient(team.create_team())
    for path in ("/operations", "/screen.js", "/screen.css"):
        assert client.get(path).status_code == 200
    assert client.get("/activity").status_code == 403
    assert client.get("/activity", headers=summary).status_code == 403
    assert client.get("/overview", headers=detail).status_code == 403
    assert client.post("/activity", headers=detail).status_code == 405
    assert client.get("/status", headers=detail).status_code == 404
    assert client.get("/v1/snapshots", headers=detail).status_code == 404
    assert client.get("/activity", headers=detail).json()["telemetry"] is None
    with patch("monitor.team.time.time", return_value=issued + team.DAY):
        r = client.get("/activity", headers=detail)
        assert r.status_code == 410 and not r.content
    digest = hashlib.sha256(summary["Authorization"].split()[1].encode()).hexdigest()
    monkeypatch.setenv("MONITOR_OPERATIONS_GRANT", f"{issued}:{digest}")
    assert (
        TestClient(team.create_team()).get("/activity", headers=summary).status_code
        == 403
    )


def test_operations_sample_aliases_and_redaction(access, monkeypatch):
    from monitor.cloud import CloudFeed
    from monitor.security import Span

    summary, issued = access
    detail = detailed_access(monkeypatch, issued)
    pool = Pool(bank_id(BANK), 1)
    data = frame("a", [10, 20, 30], 401, at=int(time.time()))
    raw = data.report.security.entries[0]
    raw.spans.append(Span(name="identity", start=1, ms=2, ok=False))
    assert pool.put(data)
    feed = CloudFeed(BANK)
    feed.view = pool.view()
    feed.last_seen = issued
    feed.expected = 1
    feed.poll = AsyncMock()
    monkeypatch.setattr(team, "CloudFeed", lambda _: feed)
    check = AsyncMock(return_value={"ms": 1, "at": int(time.time()), "reason": None})
    monkeypatch.setattr(team, "probe", check)
    with TestClient(team.create_team()) as client:
        r = client.get("/activity?environment=local", headers=detail)
        assert r.status_code == 200 and "no-store" in r.headers["cache-control"]
        for forbidden in (
            raw.trace,
            data.worker,
            "internal.invalid",
            detail["Authorization"],
            summary["Authorization"],
        ):
            assert forbidden not in r.text
        snapshot = r.json()
        assert snapshot["environments"] == ["cloud"]
        assert snapshot["link"]["state"] == "online"
        assert len(snapshot["security"]) == 21 and snapshot["events"]
        assert snapshot["rounds"] == 0 and snapshot["services"][0]["history"]
        assert snapshot["telemetry"]["usage"]["calls"] == 5
        row = snapshot["telemetry"]["security"]["entries"][0]
        assert set(row) == {
            "at",
            "operation",
            "trace",
            "status",
            "ms",
            "flags",
            "spans",
        }
        assert row["spans"] == [{"name": "identity", "start": 1, "ms": 2, "ok": False}]
        assert row["status"] == 401 and "login" in row["flags"]
        again = client.get("/activity", headers=detail).json()
        assert row == again["telemetry"]["security"]["entries"][0]
        assert "entries" not in client.get("/overview", headers=summary).text
        assert feed.poll.await_count == 1 and check.await_count == 2
        feed.view = None
        feed.problem = "offline"
        disconnected = client.get("/activity", headers=detail).json()
        assert disconnected["telemetry"] is None and not disconnected["link"]["workers"]
