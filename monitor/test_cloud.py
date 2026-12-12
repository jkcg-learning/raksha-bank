"""Private telemetry checks with synthetic inputs and no hosted deployment."""

import asyncio
import json
import secrets
import time
from unittest.mock import patch

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from raksha.signals import Signals

from monitor.agent import Agent, dashboard
from monitor.cloud import (
    PATH,
    CloudFeed,
    Publisher,
    bank_id,
    create_collector,
    secure_origin,
)
from monitor.observe import ROUTES, Summary, Usage, aggregate, attach
from monitor.pool import MAX_BYTES, MAX_WORKERS, Frame, Pool
from monitor.security import Window

BANK = "https://bank.invalid"
COLLECTOR = "https://observer.invalid"
NOW = int(time.time())


@pytest.fixture
def config(monkeypatch):
    tokens = {}
    for role in ("READ", "WRITE"):
        tokens[role] = secrets.token_urlsafe(32)
        monkeypatch.setenv(f"MONITOR_{role}_TOKEN", tokens[role])
    monkeypatch.setenv("MONITOR_BANK_ORIGIN", BANK)
    monkeypatch.setenv("MONITOR_COLLECTOR_URL", COLLECTOR)
    monkeypatch.setenv("MONITOR_EXPECTED_WORKERS", "2")
    monkeypatch.delenv("MONITOR_CA_FILE", raising=False)
    return tokens


def frame(worker, durations, code=200, at=None):
    now = time.monotonic()
    history = Window()
    for ms in durations:
        history.record("/api/login", "POST", code, Signals(started=now - ms / 1000))
    stats = {k: aggregate([]) for k in ROUTES.values()}
    stats["login"] = aggregate([(now, code, ms) for ms in durations])
    snapshot = history.snapshot()
    if at is not None:
        for entry in snapshot.entries:
            entry.at = at
    return Frame(
        worker=worker * 16,
        bank=bank_id(BANK),
        report=Summary(
            at=at or int(time.time()),
            security=snapshot,
            usage=Usage(calls=5, reserved_eur=0.1, limit_eur=10),
            **stats,
        ),
        times={
            "requests": durations,
            "login": durations,
            "chat": [],
            "web_confirm": [],
        },
    )


def auth(config, role):
    return {"Authorization": "Bearer " + config[role]}


def test_collector_scope_schema_freshness_and_no_echo(config, caplog):
    caplog.set_level("INFO", logger="uvicorn.error")
    app = create_collector()
    client = TestClient(app, base_url=COLLECTOR)
    write, read = auth(config, "WRITE"), auth(config, "READ")
    assert client.get(PATH).status_code == 401
    assert client.get(PATH, headers=write).status_code == 401
    assert client.put(PATH, headers=read).status_code == 401
    assert TestClient(app).get(PATH, headers=read).status_code == 401
    assert client.get("/openapi.json").status_code == 404
    assert client.get("/", headers=read).status_code == 404
    with patch("monitor.pool.time.time", return_value=NOW):
        data = frame("a", [10, 11], 401).model_dump()
        for bad in (
            {**data, "raw": "PRIVATE_MARKER"},
            {**data, "worker": "PRIVATE_MARKER"},
            {**data, "report": {**data["report"], "raw": "PRIVATE_MARKER"}},
            {**data, "times": {**data["times"], "login": []}},
        ):
            response = client.put(PATH, headers=write, json=bad)
            assert response.status_code == 400
            assert "PRIVATE_MARKER" not in response.text
        assert (
            client.put(PATH, headers=write, json={"raw": "x" * MAX_BYTES}).status_code
            == 400
        )
        assert (
            client.put(PATH, headers=write, json={**data, "bank": "f" * 64}).status_code
            == 409
        )
        assert "monitor_snapshot_accepted" not in caplog.messages
        assert client.put(PATH, headers=write, json=data).status_code == 204
        assert client.put(PATH, headers=write, json=data).status_code == 409
        assert caplog.messages.count("monitor_snapshot_accepted") == 1
        result = client.get(PATH, headers=read)
        assert result.headers["cache-control"] == "no-store"
        assert result.json()["report"]["security"]["requests"] == 2
        assert all(t not in result.text for t in config.values())
    with patch("monitor.pool.time.time", return_value=NOW + 21):
        assert client.put(PATH, headers=write, json=data).status_code == 409
        assert client.get(PATH, headers=read).json()["report"] is None


def test_collector_receipts_are_bounded_and_constant(config, caplog):
    caplog.set_level("INFO", logger="uvicorn.error")
    client = TestClient(create_collector(), base_url=COLLECTOR)
    for worker in ("a", "b"):
        result = client.put(
            PATH,
            headers=auth(config, "WRITE"),
            json=frame(worker, [8], at=int(time.time())).model_dump(),
        )
        assert result.status_code == 204
    assert [r.message for r in caplog.records if r.name == "uvicorn.error"] == [
        "monitor_snapshot_accepted"
    ]


def test_window_pool_replacement_and_percentiles():
    pool = Pool(bank_id(BANK), 2)
    with patch("monitor.pool.time.time", return_value=NOW):
        assert pool.put(frame("a", [90], at=NOW - 1))
        assert pool.put(frame("a", [2] * 39, 401))
        assert pool.put(frame("b", [1000], 503))
        summary = pool.view().report
        assert summary.security.requests == 40
        assert summary.security.counts["login"] == 39
        assert summary.security.failures == 1
        assert summary.login.p95 == summary.security.p95 == 2
        assert summary.login.rejected == 39 and summary.login.errors == 1
        assert summary.usage.calls == 5
        assert not pool.put(frame("b", [10], at=NOW + 1))
        for i in range(MAX_WORKERS - 2):
            assert pool.put(frame("c", [3]).model_copy(update={"worker": f"{i:016x}"}))
        assert not pool.put(frame("d", [3]))
        assert len(pool.view().report.security.entries) == 40


@pytest.mark.parametrize(
    "value",
    [
        "http://localhost:9000",
        "http://host.invalid",
        "https://u@bank.invalid",
        "https://bank.invalid/path",
        "https://bank.invalid?secret=1",
    ],
)
def test_https_origin_only(value):
    with pytest.raises(ValueError):
        secure_origin(value)


def test_separate_keys_and_origin_required(config, monkeypatch):
    monkeypatch.setenv("MONITOR_READ_TOKEN", config["WRITE"])
    with pytest.raises(ValueError):
        create_collector()
    monkeypatch.delenv("MONITOR_WRITE_TOKEN")
    with pytest.raises(ValueError):
        Publisher()
    monkeypatch.setenv("MONITOR_COLLECTOR_URL", BANK)
    with pytest.raises(ValueError):
        CloudFeed(BANK)


def test_cloud_transitions_and_no_local_fallback(config, tmp_path):
    async def run():
        pool = Pool(bank_id(BANK), 2)
        feed = CloudFeed(BANK)
        agent = Agent(BANK, feed=feed)
        with pytest.raises(ValueError):
            Agent(BANK, feed=feed, report=tmp_path / "local")
        assert pool.put(frame("a", [20, 25, 30], 401))
        feed.view = pool.view()
        assert agent.snapshot()["link"]["state"] == "partial"
        assert pool.put(frame("b", [50]))
        feed.view = pool.view()
        assert agent.snapshot()["link"]["state"] == "online"
        with patch("monitor.cloud.time.time", return_value=time.time() + 21):
            data = agent.snapshot()
            assert data["link"]["state"] == "stale"
            assert all(x["state"] == "unmeasured" for x in data["security"])
        for exc, state in (
            (PermissionError(), "unauthorized"),
            (ValueError(), "invalid"),
            (httpx.ConnectError("PRIVATE_MARKER"), "offline"),
        ):
            with patch.object(feed, "exchange", side_effect=exc):
                await feed.poll()
            snapshot = agent.snapshot()
            assert snapshot["link"]["state"] == state and snapshot["telemetry"] is None
            assert "PRIVATE_MARKER" not in json.dumps(snapshot)
            assert "login" in agent.active
        with patch.object(feed, "exchange", return_value=pool.view()):
            await feed.poll()
        data = agent.snapshot()
        assert data["events"][0]["reason"] is None
        assert data["link"]["state"] == "online"
        assert data["link"]["last_seen"] == pool.view().report.at
        local = Agent("http://127.0.0.1:5174")
        client = TestClient(dashboard(local, agent), base_url="http://127.0.0.1")
        assert client.get("/status").json()["telemetry"] is None
        response = client.get("/status?environment=cloud")
        assert response.json()["telemetry"]["security"]["requests"] == 4
        assert all(t not in response.text for t in (*config.values(), COLLECTOR))
        assert client.get("/status?environment=other").status_code == 404

    asyncio.run(run())


def test_export_fault_is_off_request_path(tmp_path):
    class Fault:
        calls = 0

        async def publish(self, *args):
            self.calls += 1
            raise RuntimeError("PRIVATE_MARKER")

    app = FastAPI()
    publisher = Fault()
    path = tmp_path / "must-not-exist"

    @app.get("/api/session")
    def session():
        return {"ok": True}

    with (
        patch("monitor.observe.PUBLISH_INTERVAL", 0.01),
        TestClient(attach(app, path, lambda _: None, publisher=publisher)) as client,
    ):
        deadline = time.monotonic() + 2
        while publisher.calls < 2 and time.monotonic() < deadline:
            time.sleep(0.01)
        assert publisher.calls >= 2
        assert client.get("/api/session").json() == {"ok": True}
        assert not path.exists()


def test_mixed_coverage_does_not_clear_alerts(config):
    pool = Pool(bank_id(BANK), 2)
    feed = CloudFeed(BANK)
    agent = Agent(BANK, feed=feed)
    with patch("monitor.pool.time.time", return_value=NOW):
        assert pool.put(frame("a", [8, 8, 8], 401))
        assert pool.put(frame("b", [2]))
        feed.view = pool.view()
        assert "Failed sign-ins" in agent.snapshot()["warnings"]
    with patch("monitor.pool.time.time", return_value=NOW + 21):
        assert pool.put(frame("b", [4]))
        feed.view = pool.view()
        result = agent.snapshot()
        assert result["link"]["state"] == "partial"
        assert "login" in agent.active
        assert all(row["state"] == "partial" for row in result["security"])
        assert pool.put(frame("a", [2]))
        feed.view = pool.view()
        assert agent.snapshot()["link"]["state"] == "online"
        assert "login" not in agent.active


def test_protection_aggregates_only_reporting_workers():
    from monitor.observe import Protection

    pool = Pool(bank_id(BANK), 2)
    with patch("monitor.pool.time.time", return_value=NOW):
        for worker, interval in (("a", 2), ("b", 10)):
            data = frame(worker, [10])
            data.report.protection = Protection(
                last_scan=NOW - interval,
                assessed=NOW,
                flagged=0,
                interval=interval,
                holds=2,
                closed_reviews=3,
                pauses_enabled=True,
            )
            assert pool.put(data)
        guard = pool.view().report.protection
        assert (guard.last_scan, guard.interval) == (NOW - 10, 2)
        assert (guard.holds, guard.closed_reviews) == (4, 6)


def test_cli_environment_separation(monkeypatch, capsys):
    from monitor.__main__ import main

    monkeypatch.delenv("MONITOR_READ_TOKEN", raising=False)
    for args in (
        ["--target", BANK, "--telemetry"],
        ["--cloud", BANK, "--demo"],
        ["--cloud", BANK, "--chat-rounds", "1"],
        ["--target", BANK, "--cloud", COLLECTOR],
        ["--cloud", BANK],
    ):
        monkeypatch.setattr("sys.argv", ["monitor", *args])
        with pytest.raises(SystemExit) as error:
            main()
        assert error.value.code == 2
    with pytest.raises(ValueError):
        Agent(BANK, report="unused")
    monkeypatch.setattr(
        "sys.argv", ["monitor", "--cloud", BANK, "--public-only", "--once"]
    )
    with patch.object(Agent, "services", return_value=None), pytest.raises(SystemExit):
        main()
    data = json.loads(capsys.readouterr().out)
    assert data["environment"] == "cloud" and data["link"]["state"] == "off"
    assert data["telemetry"] is None
