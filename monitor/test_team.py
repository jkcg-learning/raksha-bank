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
