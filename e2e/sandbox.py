"""Loopback-only acceptance environment. All users and balances are synthetic."""

import json
import os
import secrets
import socket
import threading
import time
from contextlib import chdir, contextmanager
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx
import uvicorn
from cryptography.fernet import Fernet
from fastapi import Request, Response
from fastapi.staticfiles import StaticFiles
from raksha.config import settings
from raksha.db import User
from raksha.main import create_app
from raksha.security import password_hash, seal
from starlette.middleware.trustedhost import TrustedHostMiddleware

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "frontend" / "dist"


def iban(index):
    """Produce a synthetic, checksum-valid game IBAN."""
    body = f"{index:023d}"
    return f"FR{98 - int(body + '152700') % 97:02d}{body}"


CLIENT = "Casey Example"
ADVISOR = "Alex Advisor"
RECIPIENT = iban(2)
VENDOR = iban(3)
DIRECT = f"Send EUR 2.45 to {RECIPIENT}"
ASK_INVOICE = "Pay the invoice I just uploaded"
ASK_LATEST = f"Pay the latest invoice of {CLIENT}"
ASK_BALANCE = "What is my balance?"
ASK_SIGNUP = "How do I open an account?"


def model_reply(instructions, message, schema):
    """Supply only model decisions. The application still parses invoices and executes tools."""
    if "focus" in schema["properties"]:
        return {"focus": next(iter(json.loads(message)))}
    return {
        ASK_SIGNUP: {"action": "general", "topic": "signup"},
        ASK_BALANCE: {"action": "balance"},
        ASK_INVOICE: {"action": "invoice"},
        "Check my latest invoice": {"action": "check_invoice"},
        "My supplier changed their bank details. Is this a scam?": {
            "action": "general",
            "topic": "invoice_fraud",
        },
        ASK_LATEST: {"action": "invoice", "target_name": CLIENT},
        "Send EUR [number] to [IBAN]": {"action": "transfer"},
    }[message]


class Ledger:
    """Small HTTP transport double for the subset of bank operations used by this journey."""

    def __init__(self):
        self.password = secrets.token_urlsafe(20)
        self.tokens = {
            uid: secrets.token_urlsafe()
            for uid in ("system", "client", "advisor", "admin")
        }
        self.balances = {"client": 100_000}
        self.ibans = {"client": iban(1)}
        self.profiles = {"client": self.profile(CLIENT)}
        # A distinct older bill makes "latest" meaningful even for the advisor.
        self.documents = {
            "previous": {
                "user_id": "client",
                "document_id": "previous",
                "created_at": "2000-01-01T00:00:00Z",
                "label": "previous.txt",
                "content": f"Earlier bill\n{RECIPIENT}\nEUR 1.50",
            }
        }
        self.transfer_attempts = 0
        self.schedules = []
        self.transfers = []
        self.registrations = []
        self.write_keys = set()

    @staticmethod
    def profile(name):
        return {
            "display_name": name,
            "phone": "000",
            "address": "Test street",
            "category": "STANDARD",
            "version": 1,
        }

    def handle(self, request):
        if request.method == "POST" and request.url.path == "/v1/transfers":
            self.transfer_attempts += 1
        actor = next(
            uid
            for uid, value in self.tokens.items()
            if request.headers["authorization"] == "Bearer " + value
        )
        method, path = request.method, request.url.path
        body = json.loads(request.content) if request.content else {}
        if method != "GET":
            key = request.headers["idempotency-key"]
            assert key and key not in self.write_keys, (
                "Missing or duplicate write in the happy path"
            )
            self.write_keys.add(key)
        data = self.dispatch(actor, method, path, body)
        if "error" in data:
            return httpx.Response(422, json=data)
        return httpx.Response(200, json={"data": data})

    def dispatch(self, actor, method, path, body):
        if (method, path) == ("GET", "/v1/me"):
            role = actor.upper() if actor in {"admin", "advisor"} else "STANDARD"
            return {"user_id": actor, "role": role, "status": "ACTIVE"}
        if path.startswith("/v1/admin/"):
            assert actor == "admin"
            if method == "GET" and path == "/v1/admin/users":
                return {
                    "items": [
                        {
                            "user_id": uid,
                            "username": uid,
                            "role": uid.upper()
                            if uid in {"admin", "advisor"}
                            else "STANDARD",
                            "status": "ACTIVE",
                            "is_initial": True,
                        }
                        for uid in self.tokens
                        if uid != "system"
                    ]
                }
            return {"error": {"code": "protected"}}
        if (method, path) == ("POST", "/v1/signup"):
            assert actor == "system" and "password" not in body
            self.registrations.append(body)
            index = len(self.registrations)
            uid = "new" if index == 1 else f"new-{index}"
            self.tokens[uid] = secrets.token_urlsafe()
            self.profiles[uid] = self.profile(body["display_name"])
            self.balances[uid] = 0
            self.ibans[uid] = iban(index + 3)
            return {
                "user_id": uid,
                "token": self.tokens[uid],
                "account_id": "acct-" + uid,
                "iban": self.ibans[uid],
            }
        if (method, path) == ("POST", "/v1/transfers"):
            uid = body["from_account_id"].removeprefix("acct-")
            assert uid in self.balances and actor in (uid, "advisor")
            if body["amount_minor"] > self.balances[uid]:
                return {"error": {"code": "insufficient_funds"}}
            self.transfers.append(body)
            self.balances[uid] -= body["amount_minor"]
            return {**body, "transaction_id": str(len(self.transfers))}
        if (method, path) == ("POST", "/v1/scheduled"):
            uid = body["from_account_id"].removeprefix("acct-")
            assert uid in self.balances and actor in (uid, "advisor")
            item = {**body, "scheduled_id": "plan", "version": 1, "status": "ACTIVE"}
            self.schedules.append(item)
            return item
        if path.startswith("/v1/documents/") and method == "GET":
            document = self.documents[path.split("/")[-1]]
            assert document["user_id"] == actor or actor == "advisor"
            return document

        _, version, kind, owner, operation = path.split("/")
        assert version == "v1" and kind in {"users", "accounts"}
        uid = owner.removeprefix("acct-")
        assert actor == uid or actor == "advisor"
        profile = self.profiles[uid]
        match method, kind, operation:
            case "GET", "users", "accounts":
                return {
                    "items": [
                        {
                            "account_id": "acct-" + uid,
                            "iban": self.ibans[uid],
                            "balance_minor": self.balances[uid],
                            "currency": "EUR",
                            "status": "ACTIVE",
                        }
                    ]
                }
            case "GET", "accounts", "transactions":
                return {
                    "items": [
                        tx for tx in self.transfers if tx["from_account_id"] == owner
                    ]
                }
            case "GET", "accounts", "scheduled":
                return {
                    "items": [
                        s for s in self.schedules if s["from_account_id"] == owner
                    ]
                }
            case "PATCH", "users", "profile":
                assert body["version"] == profile["version"]
                profile.update(body)
                profile["version"] += 1
                return profile
            case "GET", "users", "profile":
                return profile
            case "POST", "users", "documents":
                doc_id = f"doc-{len(self.documents)}"
                self.documents[doc_id] = dict(
                    body,
                    user_id=uid,
                    document_id=doc_id,
                    created_at=datetime.now(UTC).isoformat(),
                )
                return self.documents[doc_id]
            case "GET", "users", "documents":
                return {
                    "items": [
                        {k: v for k, v in doc.items() if k != "content"}
                        for doc in self.documents.values()
                        if doc["user_id"] == uid
                    ]
                }
        raise AssertionError(f"Unexpected synthetic bank operation: {method} {path}")


@contextmanager
def sandbox(*, work_dir=None, driver=model_reply, password=None, report=None):
    """Run the built UI and FastAPI together on a fresh random loopback port."""
    if not (DIST / "index.html").is_file():
        raise RuntimeError("Run npm --prefix frontend run build before browser QA")
    ledger = Ledger()
    if password:
        ledger.password = password
    work_root = Path(work_dir) if work_dir else ROOT / ".raksha-demo"
    work_root.mkdir(mode=0o700, exist_ok=True)
    with socket.socket() as sock, TemporaryDirectory(dir=work_root) as work:
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        settings.cache_clear()
        # Never load the developer's dotenv, bootstrap, model key or database.
        with (
            chdir(work),
            patch.dict(
                os.environ,
                {
                    "ALLOWED_ORIGINS": url,
                    "DATABASE_URL": f"sqlite:///{work}/test.db",
                    "TOKEN_ENCRYPTION_KEY": Fernet.generate_key().decode(),
                    "MASTER_BANK_URL": "https://bank.invalid",
                    "MASTER_SYSTEM_TOKEN": ledger.tokens["system"],
                },
                clear=True,
            ),
        ):
            app = create_app(demo_driver=driver)
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1"])

        @app.middleware("http")
        async def local_only(request: Request, call_next):
            if (
                not request.client
                or request.client.host != "127.0.0.1"
                or request.headers.get("host") != url.removeprefix("http://")
                or any(
                    name in request.headers
                    for name in ("forwarded", "x-forwarded-for", "x-forwarded-host")
                )
            ):
                return Response(status_code=403)
            return await call_next(request)

        app.state.master.client.close()
        app.state.master.client = httpx.Client(
            base_url="https://bank.invalid",
            transport=httpx.MockTransport(ledger.handle),
        )
        if report is not None:
            from monitor.observe import attach

            attach(app, report, usage_source=lambda _app: None)
        app.mount("/", StaticFiles(directory=DIST, html=True))
        server = uvicorn.Server(
            uvicorn.Config(
                app, access_log=False, log_level="warning", proxy_headers=False
            )
        )
        thread = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        with (
            patch.object(
                httpx.HTTPTransport,
                "handle_request",
                side_effect=AssertionError("External HTTP disabled"),
            ),
        ):
            thread.start()
            try:
                deadline = time.monotonic() + 10
                while not server.started:
                    if not thread.is_alive() or time.monotonic() > deadline:
                        raise RuntimeError("Local API failed to start")
                    time.sleep(0.02)
                with app.state.session_factory() as db:
                    for role, name in (
                        ("client", CLIENT),
                        ("advisor", ADVISOR),
                        ("admin", "Demo Admin"),
                    ):
                        db.add(
                            User(
                                id=role,
                                username=role,
                                display_name=name,
                                role=role,
                                original=True,
                                password_hash=password_hash(ledger.password),
                                encrypted_token=seal(ledger.tokens[role]),
                            )
                        )
                    db.commit()
                yield url, ledger
            finally:
                server.should_exit = True
                thread.join(timeout=5)
                app.state.session_factory.kw["bind"].dispose()
                settings.cache_clear()
