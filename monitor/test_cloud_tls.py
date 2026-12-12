"""Loopback-only HTTPS integration with disposable keys and two ASGI workers."""

import asyncio
import ipaddress
import json
import secrets
import socket
import threading
import time
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import uvicorn
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import FastAPI, Response
from fastapi.testclient import TestClient
from raksha import signals

from monitor.agent import Agent
from monitor.cloud import CloudFeed, Publisher, create_collector
from monitor.observe import attach


def certificate(directory):
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "localhost")])
    now = datetime.now(UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(minutes=10))
        .add_extension(
            x509.SubjectAlternativeName(
                [x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]
            ),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )
    certificate, private = directory / "cert.pem", directory / "test.key"
    certificate.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    private.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    return str(certificate), str(private)


def worker():
    app = FastAPI()

    @app.get("/api/session")
    def session():
        return {"message": "PRIVATE_MARKER"}

    @app.get("/api/account")
    def account():
        signals.flag("identity")
        return Response(status_code=403)

    return TestClient(
        attach(app, path=None, usage_source=lambda app: None, publisher=Publisher())
    )


def test_private_https_round_trip(tmp_path, monkeypatch):
    bank = "https://bank.invalid"
    read, write = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    monkeypatch.setenv("MONITOR_READ_TOKEN", read)
    monkeypatch.setenv("MONITOR_WRITE_TOKEN", write)
    monkeypatch.setenv("MONITOR_BANK_ORIGIN", bank)
    monkeypatch.setenv("MONITOR_EXPECTED_WORKERS", "2")
    monkeypatch.delenv("MONITOR_CA_FILE", raising=False)
    cert, key = certificate(tmp_path)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        url = f"https://127.0.0.1:{sock.getsockname()[1]}"
        monkeypatch.setenv("MONITOR_COLLECTOR_URL", url)
        server = uvicorn.Server(
            uvicorn.Config(
                create_collector(),
                ssl_certfile=cert,
                ssl_keyfile=key,
                access_log=False,
                proxy_headers=False,
                log_level="warning",
            )
        )
        thread = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        thread.start()
        try:
            deadline = time.monotonic() + 5
            while not server.started:
                assert time.monotonic() < deadline and thread.is_alive()
                time.sleep(0.01)
            untrusted = CloudFeed(bank)
            asyncio.run(untrusted.poll())
            assert untrusted.state() == "offline"
            monkeypatch.setenv("MONITOR_CA_FILE", cert)
            wrong = CloudFeed("https://different.invalid")
            asyncio.run(wrong.poll())
            assert wrong.state() == "invalid"
            feed = CloudFeed(bank)
            agent = Agent(bank, feed=feed)
            with (
                patch("monitor.observe.PUBLISH_INTERVAL", 0.25),
                worker() as one,
                worker() as two,
            ):
                assert one.get("/api/session?hidden=PRIVATE_MARKER").status_code == 200
                assert two.get("/api/account").status_code == 403
                deadline = time.monotonic() + 7
                while time.monotonic() < deadline:
                    asyncio.run(feed.poll())
                    data = agent.snapshot()
                    if (
                        data["telemetry"]
                        and data["telemetry"]["security"]["requests"] == 2
                    ):
                        break
                    time.sleep(0.1)
                assert data["link"]["state"] == "online"
                assert len(data["link"]["workers"]) == 2
                snapshot = data["telemetry"]["security"]
                assert snapshot["counts"]["identity"] == 1
                assert {r["operation"] for r in snapshot["entries"]} == {
                    "Session",
                    "Account",
                }
                assert all(
                    item not in json.dumps(data)
                    for item in (read, write, "PRIVATE_MARKER", url)
                )
        finally:
            server.should_exit = True
            thread.join(timeout=5)
        asyncio.run(feed.poll())
        assert agent.snapshot()["telemetry"] is None
        assert feed.state() == "offline"
