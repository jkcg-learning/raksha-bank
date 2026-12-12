"""Call the master bank with scoped tokens and safe response handling."""

from typing import Any

import httpx

from .config import settings
from .security import BankError


def normalize_role(value: str) -> str:
    """Map organizer category roles to the application permission roles."""
    return {
        "STANDARD": "client",
        "PREMIUM": "client",
        "CLIENT": "client",
        "ADVISOR": "advisor",
        "ADMIN": "admin",
    }.get(value.upper(), "unknown")


SAFE_ERRORS = {
    "limit": "This payment exceeds the available five-minute transfer limit.",
    "insufficient_funds": "There are insufficient funds for this payment.",
    "protected": "Original game users cannot be modified in this way.",
    "version": "This record changed. Refresh it and try again.",
    "username_taken": "That username is already in use.",
    "unknown_iban": "The master bank does not recognize this IBAN.",
    "paused": "Transfers are paused by the organizers. Try again when play resumes.",
    "signup_cap": "The bank has reached the organizer's sign-up limit.",
    "upload_cap": "This user has reached the document upload limit.",
    "too_large": "Documents must not exceed 2 MiB.",
    "unauthorized": "This game identity is no longer active. Please contact the team.",
    "not_found": "The requested record is unavailable.",
}


class MasterBank:
    """Provide bounded, non-redirecting calls to the trusted bank origin."""

    def __init__(self, client: httpx.Client | None = None) -> None:
        self.client = client or httpx.Client(
            base_url=settings().master_bank_url, timeout=3, follow_redirects=False
        )

    def call(
        self,
        method: str,
        path: str,
        token: str,
        body: dict[str, Any] | None = None,
        key: str | None = None,
    ) -> Any:
        """Execute a bank request without logging or returning credentials."""
        headers = {"Authorization": f"Bearer {token}"}
        if method != "GET":
            if not key:
                raise ValueError("Every master-bank write requires a stable idempotency key")
            headers["Idempotency-Key"] = key
        try:
            payload = (
                {
                    k: v.upper()
                    if k in {"category", "status", "frequency"} and isinstance(v, str)
                    else v
                    for k, v in body.items()
                }
                if body
                else body
            )
            response = self.client.request(method, path, headers=headers, json=payload)
            result = response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise BankError(
                502,
                "master_unavailable",
                "The master bank is temporarily unavailable. Retry the same operation.",
            ) from error
        if not response.is_success or "error" in result:
            code = result.get("error", {}).get("code", "master_error")
            raise BankError(
                response.status_code if 400 <= response.status_code < 500 else 502,
                code,
                SAFE_ERRORS.get(code, "The master bank could not complete this operation."),
            )
        return result["data"]


def items(data: Any) -> list[dict[str, Any]]:
    """Extract a list page without guessing pagination metadata."""
    return data.get("items", []) if isinstance(data, dict) else data
