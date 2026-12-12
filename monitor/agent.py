"""Loopback-only operator routes. The hosted viewer imports the engine separately."""

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .engine import LOCAL_HOSTS, Agent

__all__ = ["LOCAL_HOSTS", "Agent", "dashboard"]

STATIC = Path(__file__).parent / "static"


def dashboard(agent, cloud=None):
    sources = {agent.environment: agent}
    if cloud:
        if agent.environment != "local" or cloud.environment != "cloud":
            raise ValueError("Expected distinct local and cloud targets")
        sources["cloud"] = cloud

    @asynccontextmanager
    async def lifespan(_app):
        tasks = [
            asyncio.create_task(watch())
            for source in sources.values()
            for watch in (
                source.watch_services,
                source.watch_chat,
                source.watch_security,
            )
        ]
        try:
            yield
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    app = FastAPI(lifespan=lifespan, openapi_url=None, docs_url=None, redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    @app.middleware("http")
    async def private(request, call_next):
        response = await call_next(request)
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            }
        )
        return response

    @app.get("/status")
    async def status(environment: str = ""):
        source = sources.get(environment) if environment else agent
        if source is None:
            raise HTTPException(404, "Environment is not configured")
        data = source.snapshot()
        data["environments"] = list(sources)
        if cloud and source is not cloud:
            data["cloud_state"] = cloud.feed.state() if cloud.feed else "off"
        return data

    @app.get("/")
    async def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/screen.css")
    async def css():
        return FileResponse(STATIC / "screen.css")

    @app.get("/screen.js")
    async def js():
        return FileResponse(STATIC / "screen.js")

    return app
