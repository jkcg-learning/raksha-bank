"""Private HTTPS telemetry. The collector has no bank session or application routes."""

import asyncio
import hashlib
import logging
import os
import re
import secrets
import ssl
import time
from contextlib import asynccontextmanager, suppress

import httpx
from fastapi import FastAPI, Request, Response
from pydantic import ValidationError

from .observe import Summary, attach
from .pool import MAX_BYTES, TTL, Frame, Pool, View
from .probes import origin

PATH = "/v1/snapshots"


def secure_origin(value):
    try:
        url = origin(value)
        if url.startswith("https://") and not any(c in value for c in "@?#"):
            return url
    except (ValueError, httpx.InvalidURL):
        pass
    raise ValueError("A plain HTTPS origin is required")


def bank_id(target):
    return hashlib.sha256(secure_origin(target).encode()).hexdigest()


def key(role):
    name = f"MONITOR_{role}_TOKEN"
    value = os.getenv(name, "")
    if not re.fullmatch(r"[a-zA-Z0-9_-]{43,128}", value):
        raise ValueError(f"Configure {name} with a separate random URL-safe secret")
    return value


async def limited(chunks):
    data = bytearray()
    async for chunk in chunks:
        if len(data) + len(chunk) > MAX_BYTES:
            raise ValueError("Snapshot too large")
        data.extend(chunk)
    return bytes(data)


def create_collector():
    """Private, one-process collector with separate read and write credentials."""
    read, write = key("READ"), key("WRITE")
    if secrets.compare_digest(read, write):
        raise ValueError("Read and write credentials must differ")
    pool = Pool(
        bank_id(os.getenv("MONITOR_BANK_ORIGIN", "")),
        int(os.getenv("MONITOR_EXPECTED_WORKERS", "1")),
    )
    last_notice = None

    async def expire_idle():
        while True:
            await asyncio.sleep(5)
            pool.expire(int(time.time()))

    @asynccontextmanager
    async def lifespan(_app):
        task = asyncio.create_task(expire_idle())
        try:
            yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    app = FastAPI(lifespan=lifespan, openapi_url=None, docs_url=None, redoc_url=None)
    headers = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}

    @app.api_route(PATH, methods=["GET", "PUT"])
    async def snapshots(request: Request):
        nonlocal last_notice
        reading = request.method == "GET"
        expected = ("Bearer " + (read if reading else write)).encode()
        auth = request.headers.getlist("authorization")
        if (
            request.scope["scheme"] != "https"
            or len(auth) != 1
            or not secrets.compare_digest(auth[0].encode("latin-1"), expected)
        ):
            return Response(status_code=401, headers=headers)
        if reading:
            return Response(
                pool.view().model_dump_json(),
                media_type="application/json",
                headers=headers,
            )
        if request.headers.get("content-type") != "application/json":
            return Response(status_code=415, headers=headers)
        try:
            frame = Frame.model_validate_json(await limited(request.stream()))
        except (ValidationError, ValueError):
            return Response(status_code=400, headers=headers)
        if not pool.put(frame):
            return Response(status_code=409, headers=headers)
        # A fixed, infrequent receipt lets operators verify ingestion on a
        # private deployment without shipping payloads or request identifiers.
        now = time.monotonic()
        if last_notice is None or now - last_notice >= 60:
            logging.getLogger("uvicorn.error").info("monitor_snapshot_accepted")
            last_notice = now
        return Response(status_code=204, headers=headers)

    return app


class Channel:
    """Bind credentials to a dedicated TLS origin, with no redirects or ambient proxies."""

    def __init__(self, target, role):
        self.bank = bank_id(target)
        collector = secure_origin(os.getenv("MONITOR_COLLECTOR_URL", ""))
        if secure_origin(target) == collector:
            raise ValueError("Use a separate collector origin")
        self.url = collector + PATH
        self._token = key(role)
        cafile = os.getenv("MONITOR_CA_FILE") or None
        cert = os.getenv("MONITOR_CERT_PEM")
        if cert is not None and (not cert or cafile):
            raise ValueError("Use one nonempty TLS trust source")
        self._tls = ssl.create_default_context(cafile=cafile, cadata=cert)

    async def exchange(self, frame=None):
        data = frame.model_dump_json().encode() if frame else None
        if data and len(data) > MAX_BYTES:
            raise ValueError("Oversized upload")
        headers = {
            "Authorization": "Bearer " + self._token,
            "Accept-Encoding": "identity",
            "Content-Type": "application/json",
        }
        async with (
            asyncio.timeout(4),
            httpx.AsyncClient(
                verify=self._tls, trust_env=False, follow_redirects=False, timeout=3
            ) as client,
            client.stream(
                "PUT" if data else "GET", self.url, content=data, headers=headers
            ) as response,
        ):
            if response.status_code in (401, 403):
                raise PermissionError
            if data:
                if response.status_code != 204:
                    raise ValueError("Upload not acknowledged")
                return None
            if (
                response.status_code != 200
                or response.headers.get("content-encoding", "identity") != "identity"
                or response.headers.get("content-type", "").split(";")[0]
                != "application/json"
            ):
                raise ValueError("Invalid response")
            view = View.model_validate_json(await limited(response.aiter_bytes()))
            if view.bank != self.bank:
                raise ValueError("Mismatched bank")
            return view


class Publisher(Channel):
    def __init__(self):
        super().__init__(os.getenv("MONITOR_BANK_ORIGIN", ""), "WRITE")
        self.worker = secrets.token_hex(8)

    async def publish(self, at, snapshot, usage, times):
        if snapshot["security"] is None:
            return
        frame = Frame(
            bank=self.bank,
            worker=self.worker,
            report=Summary(at=at, usage=usage, **snapshot),
            times=times,
        )
        await self.exchange(frame)


def create_observed_app():
    """Opt-in cloud API factory. No public telemetry route or shared local file."""
    from raksha.main import create_app

    publisher = Publisher()
    return attach(create_app(), path=None, publisher=publisher)


class CloudFeed(Channel):
    def __init__(self, target):
        super().__init__(target, "READ")
        self.view = None
        self.problem = "connecting"
        self.last_seen = None
        self.expected = None

    async def poll(self):
        try:
            view = await self.exchange()
        except PermissionError:
            self.view, self.problem = None, "unauthorized"
        except (httpx.HTTPError, TimeoutError, OSError):
            self.view, self.problem = None, "offline"
        except (ValueError, TypeError):
            self.view, self.problem = None, "invalid"
        else:
            self.view = view
            self.expected = view.expected
            if view.report and self.state() in ("online", "partial"):
                self.last_seen = view.report.at

    def state(self):
        if not self.view:
            return self.problem
        now = int(time.time())
        if not 0 <= now - self.view.at <= TTL or any(
            not 0 <= now - s.at <= TTL for s in self.view.workers
        ):
            return "stale"
        if not self.view.workers:
            return "offline"
        if len(self.view.workers) < self.view.expected:
            return "partial"
        return "online"

    def snapshot(self):
        state = self.state()
        active = state in ("online", "partial")
        return {
            "state": state,
            "last_seen": self.last_seen,
            "expected": self.expected,
            "workers": [s.model_dump() for s in self.view.workers] if active else [],
        }, self.view.report.model_dump() if active else None
