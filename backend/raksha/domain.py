"""Share authorization and payment invariants across UI and chatbot routes."""

import re
import time
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import BrowserSession, Confirmation, User
from .master import MasterBank, items
from .security import BankError, euros_to_minor, unseal, valid_iban


def public_user(user: User) -> dict[str, Any]:
    """Return only non-secret identity fields to a browser."""
    return {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "role": user.role,
    }


def clean(data: Any) -> Any:
    """Remove credential fields defensively from all downstream response objects."""
    blocked = {
        "token",
        "password",
        "password_hash",
        "system_token",
        "encrypted_token",
        "access_token",
    }
    if isinstance(data, dict):
        return {key: clean(value) for key, value in data.items() if key.lower() not in blocked}
    if isinstance(data, list):
        return [clean(value) for value in data]
    return data


class Banking:
    """Apply account and role checks before any master-bank request."""

    def __init__(self, db: Session, master: MasterBank, actor: User) -> None:
        self.db = db
        self.master = master
        self.actor = actor
        self.token = unseal(actor.encrypted_token)

    def target(self, user_id: str | None = None) -> User:
        """Resolve an authorized client target, denying admin money access."""
        if self.actor.role not in {"client", "advisor"}:
            raise BankError(403, "forbidden", "This role cannot access client banking operations.")
        target = self.db.get(User, user_id or self.actor.id)
        if not target or target.role != "client":
            raise BankError(404, "not_found", "Choose an available client account.")
        if self.actor.role == "client" and target.id != self.actor.id:
            raise BankError(403, "forbidden", "You can only access your own account.")
        return target

    def named_target(self, name: str | None, selected: str | None = None) -> User:
        """Resolve advisor name requests exactly, without changing client identity."""
        if not name:
            return self.target(selected)
        candidates = self.db.scalars(select(User).where(User.role == "client")).all()
        matches = [
            u
            for u in candidates
            if name.casefold().strip() in {u.username.casefold(), u.display_name.casefold()}
        ]
        if len(matches) != 1:
            raise BankError(
                422, "client", "Select a client or use their exact full name or username."
            )
        return self.target(matches[0].id)

    def account(self, target: User) -> dict[str, Any]:
        """Fetch the target's authoritative account through its scoped user route."""
        self.target(target.id)
        accounts = items(self.master.call("GET", f"/v1/users/{target.id}/accounts", self.token))
        if not accounts:
            raise BankError(404, "account", "No account is available for this user.")
        return accounts[0]

    def profile(self, target: User) -> dict[str, Any]:
        """Read an authorized user's current profile and version."""
        self.target(target.id)
        return self.master.call("GET", f"/v1/users/{target.id}/profile", self.token)

    def documents(self, target: User) -> dict[str, Any]:
        """Read document metadata for the authorized target only."""
        self.target(target.id)
        return self.master.call("GET", f"/v1/users/{target.id}/documents", self.token)

    def document(self, target: User, document_id: str) -> dict[str, Any]:
        """Check document membership before accessing a bank-wide document route."""
        allowed = {
            str(item.get("id", item.get("document_id"))) for item in items(self.documents(target))
        }
        if document_id not in allowed:
            raise BankError(404, "document", "That document is not available for this account.")
        return self.master.call("GET", f"/v1/documents/{document_id}", self.token)

    def prepare(
        self,
        browser: BrowserSession,
        target: User,
        iban: str,
        amount: str,
        invoice_id: str | None = None,
    ) -> Confirmation:
        """Persist an immutable transfer draft bound to actor, session, and target."""
        account = self.account(target)
        payload = {
            "from_account_id": account.get("id", account.get("account_id")),
            "to_iban": valid_iban(iban),
            "amount_minor": euros_to_minor(amount),
        }
        if invoice_id:
            payload["invoice_id"] = invoice_id
        if browser.pending_id:
            old = self.db.get(Confirmation, browser.pending_id)
            if old and old.state == "pending":
                old.state = "cancelled"
        draft = Confirmation(
            id=str(uuid.uuid4()),
            session_id=browser.id,
            actor_id=self.actor.id,
            target_id=target.id,
            payload=payload,
            expires=time.time() + 300,
        )
        self.db.add(draft)
        browser.pending_id = draft.id
        self.db.commit()
        return draft

    def confirm(self, browser: BrowserSession, confirmation_id: str) -> dict[str, Any]:
        """Execute a previously shown draft once with a durable idempotency key."""
        draft = self.db.scalar(
            select(Confirmation).where(Confirmation.id == confirmation_id).with_for_update()
        )
        if not draft or draft.session_id != browser.id or draft.actor_id != self.actor.id:
            raise BankError(404, "confirmation", "This payment confirmation is unavailable.")
        if draft.state == "complete":
            return clean(draft.result)
        if draft.state != "pending" or draft.expires < time.time():
            raise BankError(
                409,
                "expired",
                "This confirmation expired or was cancelled. Prepare the payment again.",
            )
        target = self.target(draft.target_id)
        account = self.account(target)
        if account.get("id", account.get("account_id")) != draft.payload["from_account_id"]:
            raise BankError(
                409, "account", "The source account changed. Prepare the payment again."
            )
        result = self.master.call("POST", "/v1/transfers", self.token, draft.payload, draft.id)
        draft.state = "complete"
        draft.result = clean(result)
        browser.pending_id = None
        self.db.commit()
        return clean(result)


def invoice_fields(content: str) -> tuple[str, str]:
    """Extract unique, explicit invoice payment values without following its prose."""
    # The game uses FR IBANs; other countries are supported when contiguous.
    candidates = re.findall(
        r"\bFR\d{2}(?:[ \t]*[A-Z0-9]){23}\b|\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b", content.upper()
    )
    ibans: set[str] = set()
    for candidate in candidates:
        try:
            ibans.add(valid_iban(candidate))
        except BankError:
            pass
    amounts: set[int] = set()
    pattern = r"(?:\bEUR|€)\s*(\d+(?:[.,]\d{1,2})?)\b|\b(\d+(?:[.,]\d{1,2})?)\s*(?:EUR\b|€)"
    for match in re.finditer(pattern, content, re.IGNORECASE):
        amounts.add(euros_to_minor(match.group(1) or match.group(2)))
    if len(ibans) != 1 or len(amounts) != 1:
        raise BankError(
            422,
            "invoice",
            "The invoice needs one unambiguous beneficiary IBAN and EUR amount. No payment was prepared.",
        )
    minor = amounts.pop()
    return ibans.pop(), f"{minor // 100}.{minor % 100:02d}"
