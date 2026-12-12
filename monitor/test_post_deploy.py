"""Rehearse the post-deployment check entirely in process."""

import asyncio

import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi.responses import HTMLResponse
from raksha.config import settings
from raksha.main import create_app

from .post_deploy import check
from .probes import ProbeError

TARGET = "https://bank.invalid"


@pytest.mark.parametrize("secure", [True, False])
def test_guest_check_uses_real_api_without_a_model(tmp_path, monkeypatch, secure):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/guest.db")
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("MISTRAL_API_KEY", "")
    monkeypatch.setenv("ALLOWED_ORIGINS", TARGET)
    monkeypatch.setenv("SECURE_COOKIES", str(secure))
    settings.cache_clear()
    app = create_app()

    @app.get("/")
    def home():
        return HTMLResponse('<div id="root">Raksha Bank</div>')

    async def rehearse():
        async with app.router.lifespan_context(app):
            app.state.monitor.scan(app.state.session_factory)
            await check(TARGET, httpx.ASGITransport(app=app))

    try:
        if secure:
            asyncio.run(rehearse())
        else:
            with pytest.raises(ProbeError, match="guest session"):
                asyncio.run(rehearse())
    finally:
        settings.cache_clear()


def test_demo_or_old_deployment_never_receives_chat():
    def handle(request):
        assert request.method == "GET"
        if request.url.path == "/":
            return httpx.Response(200, text='<div id="root">Raksha Bank</div>')
        if request.url.path == "/healthz":
            return httpx.Response(200, json={"status": "ok"})
        return httpx.Response(
            200,
            headers={"Set-Cookie": "raksha_session=test; Secure; HttpOnly; Path=/"},
            json={
                "user": None,
                "csrf_token": "test",
                "demo": True,
                "payment_hold_until": None,
            },
        )

    with pytest.raises(ProbeError, match="guest session"):
        asyncio.run(check(TARGET, httpx.MockTransport(handle)))
