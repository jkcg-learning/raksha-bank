"""Verify the approved HTTPS deployment using a disposable guest session."""

import asyncio
import os

import httpx

from .probes import ProbeError, origin, request


async def check(value, transport=None):
    """Keep the request target independent of event payloads and never log replies."""
    target = origin(value)
    if not target.startswith("https://"):
        raise ValueError("HTTPS required")
    async with (
        asyncio.timeout(45),
        httpx.AsyncClient(
            base_url=target,
            trust_env=False,
            follow_redirects=False,
            timeout=10,
            transport=transport,
        ) as client,
    ):
        await request(client, "/")
        if (await request(client, "/healthz")).get("status") != "ok":
            raise ProbeError("readiness")
        print("Homepage and database readiness passed.")
        session = await request(client, "/api/session")
        cookies = [c for c in client.cookies.jar if c.name == "raksha_session"]
        if (
            session.get("user", True) is not None
            or session.get("demo") is not False
            or session.get("payment_hold_until", True) is not None
            or not session.get("csrf_token")
            or len(cookies) != 1
            or not cookies[0].secure
            or not cookies[0].has_nonstandard_attr("HttpOnly")
        ):
            raise ProbeError("guest session")
        async with client.stream("GET", "/api/admin/security") as response:
            if response.status_code != 401:
                raise ProbeError("admin isolation")
        print("Secure guest session and admin isolation passed.")
        # This exact command is handled by the API before any model routing.
        reply = await request(
            client,
            "/api/chat",
            headers={"Origin": target, "X-CSRF-Token": session["csrf_token"]},
            json={"message": "Check my session security"},
        )
        if (
            set(reply) != {"message", "warning"}
            or reply["warning"] is not False
            or "last review scan ran within 30 seconds" not in reply["message"]
        ):
            raise ProbeError("chat and scan freshness")
        if (
            session.get("chat_available") is not True
            or type(session.get("model_configured")) is not bool
        ):
            raise ProbeError("chat capabilities")
        # This specific FAQ is answered locally even with a model configured.
        signup = await request(
            client,
            "/api/chat",
            headers={"Origin": target, "X-CSRF-Token": session["csrf_token"]},
            json={"message": "How do I open an account?"},
        )
        if (
            set(signup) != {"message", "warning"}
            or "reference iban" not in signup["message"].lower()
        ):
            raise ProbeError("guest signup guidance")
        print(
            "Guest signup guidance, security chat and review scan freshness passed. No model tested."
        )


if __name__ == "__main__":
    if not os.getenv("RAKSHA_PUBLIC_ORIGIN"):
        raise SystemExit("Set RAKSHA_PUBLIC_ORIGIN to the approved HTTPS origin.")
    try:
        asyncio.run(check(os.environ["RAKSHA_PUBLIC_ORIGIN"]))
    except ProbeError as error:
        raise SystemExit(f"Guest check failed ({error}).") from None
    except Exception:  # noqa: BLE001 - prevent disclosure of headers or response data
        raise SystemExit(
            "Guest check failed. Verify origin, TLS and response format."
        ) from None
