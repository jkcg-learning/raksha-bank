"""Share authorization and payment invariants across UI and chatbot routes."""

import re
import time
import uuid
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import signals
from .db import BrowserSession, Confirmation, User
from .master import MasterBank, items, unavailable
from .monitor import require_payments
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
        if any(key.lower() in blocked for key in data):
            signals.flag("credential")
            signals.flag("contained")
        return {
            key: value.lower()
            if key in {"category", "status", "frequency"} and isinstance(value, str)
            else clean(value)
            for key, value in data.items()
            if key.lower() not in blocked
        }
    if isinstance(data, list):
        return [clean(value) for value in data]
    return data


def public_page(data: Any) -> dict[str, Any]:
    """Provide one browser list shape for both bare lists and paginated responses."""
    records = items(data)
    return clean(data if isinstance(data, dict) else {"items": records})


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
        target = self.target(matches[0].id)
        if selected and selected != target.id:
            raise BankError(409, "client", "Switch to the named client before continuing.")
        return target

    def account(self, target: User) -> dict[str, Any]:
        """Fetch the target's authoritative account through its scoped user route."""
        self.target(target.id)
        accounts = items(self.master.call("GET", f"/v1/users/{target.id}/accounts", self.token))
        if not accounts:
            raise BankError(404, "account", "No account is available for this user.")
        account = accounts[0]
        account_id = account.get("account_id") or account.get("id")
        if not account_id or any(
            account.get(field, target.id) != target.id for field in ("owner_id", "user_id")
        ):
            raise unavailable("GET")
        signals.observe_balance(account_id, account.get("balance_minor"))
        return {**account, "account_id": account_id}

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

    def lock_session(self, browser: BrowserSession) -> None:
        """Serialize draft changes and read the current pointer after acquiring the lock."""
        current = self.db.get(
            BrowserSession, browser.id, with_for_update=True, populate_existing=True
        )
        if not current or current.user_id != self.actor.id or current.expires <= time.time():
            raise BankError(401, "session", "Log in again before reviewing a payment.")

    def discard_pending(self, browser: BrowserSession) -> None:
        """Invalidate the current preview while holding the session lock."""
        if browser.pending_id:
            old = self.db.get(Confirmation, browser.pending_id)
            if old and old.state == "pending":
                old.state = "cancelled"
            browser.pending_id = None

    def prepare(
        self,
        browser: BrowserSession,
        target: User,
        iban: str,
        amount: str,
        *,
        channel: Literal["web", "chat"] = "web",
        selection: str | None = None,
        source_document: dict[str, str] | None = None,
    ) -> Confirmation:
        """Persist an immutable transfer draft bound to actor, session, and target."""
        account = self.account(target)
        payload = {
            "from_account_id": account["account_id"],
            "to_iban": valid_iban(iban),
            "amount_minor": euros_to_minor(amount),
        }
        self.lock_session(browser)
        require_payments(self.db, browser)
        self.discard_pending(browser)
        draft = Confirmation(
            id=str(uuid.uuid4()),
            session_id=browser.id,
            actor_id=self.actor.id,
            target_id=target.id,
            # Store review context separately from wire fields in the existing JSON column.
            payload={"payment": payload, "channel": channel, "selection": selection},
            expires=time.time() + 300,
        )
        if source_document is not None:
            draft.payload["document"] = source_document
        self.db.add(draft)
        browser.pending_id = draft.id
        self.db.commit()
        signals.flag("draft")
        return draft

    def reviewed(
        self,
        browser: BrowserSession,
        confirmation_id: str,
        channel: Literal["web", "chat"],
        selection: str | None,
    ) -> Confirmation:
        """Match the displayed review to this session, channel and advisor workspace."""
        self.lock_session(browser)
        draft = self.db.get(
            Confirmation, confirmation_id, with_for_update=True, populate_existing=True
        )
        if not draft or draft.session_id != browser.id or draft.actor_id != self.actor.id:
            raise BankError(404, "confirmation", "This payment confirmation is unavailable.")
        if (
            draft.payload.get("channel") != channel
            or draft.payload.get("selection") != selection
            or (draft.state == "pending" and browser.pending_id != draft.id)
        ):
            raise BankError(
                409, "confirmation", "Payment context changed. Review the payment again."
            )
        if draft.state == "unknown":
            raise unavailable("POST")
        return draft

    @signals.timed("payment")
    def confirm(self, browser: BrowserSession, draft: Confirmation) -> dict[str, Any]:
        """Execute a locked, reviewed draft once with a durable idempotency key."""
        if draft.state == "complete":
            return clean(draft.result)
        if draft.state != "pending" or draft.expires < time.time():
            raise BankError(
                409,
                "expired",
                "This confirmation expired or was cancelled. Prepare the payment again.",
            )
        require_payments(self.db, browser)
        target = self.target(draft.target_id)
        account = self.account(target)
        if account["account_id"] != draft.payload["payment"]["from_account_id"]:
            raise BankError(
                409, "account", "The source account changed. Prepare the payment again."
            )
        try:
            result = clean(
                self.master.call(
                    "POST", "/v1/transfers", self.token, draft.payload["payment"], draft.id
                )
            )
            if (
                not isinstance(result, dict)
                or not result
                or result.get("booked", True) is not True
                or result.get("success", True) is not True
                or result.get("status") in ("failed", "rejected", "pending", "cancelled")
            ):
                raise unavailable("POST")
        except BankError as error:
            if error.code == "outcome_unknown":
                # Do not let a later confirm or cancellation misrepresent an ambiguous write.
                draft.state = "unknown"
                browser.pending_id = None
                self.db.commit()
                signals.flag("uncertain")
                signals.flag("contained")
            raise
        draft.state = "complete"
        draft.result = result
        browser.pending_id = None
        amount = draft.payload["payment"]["amount_minor"]
        self.db.commit()
        signals.booked(amount)
        return result


# The game uses FR IBANs; other countries are supported when contiguous.
IBAN_PATTERN = re.compile(
    r"\bFR\d{2}(?:[ \t]*[A-Z0-9]){23}\b|\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b", re.IGNORECASE
)


# Lines that state the total or ask for payment (English and French invoices).
TOTAL_LINE = re.compile(
    r"\b(?:total|amount\s+due|balance\s+due|to\s+pay|please\s+pay|pay|net\s+[àa]\s+payer|"
    r"[àa]\s+payer|montant|solde|payer|veuillez\s+(?:r[ée]gler|payer))\b",
    re.IGNORECASE,
)


def invoice_fields(content: str) -> tuple[str, str]:
    """Extract unique, explicit invoice payment values without following its prose."""
    ibans: set[str] = set()
    for candidate in IBAN_PATTERN.findall(content):
        try:
            ibans.add(valid_iban(candidate))
        except BankError:
            pass
    amounts: set[int] = set()
    # Itemized invoices list line amounts plus a total. A line that names the total or asks
    # for payment decides, but only when every such line agrees on one well-formed amount.
    totals: set[int] = set()
    total_error = False
    error: BankError | None = None
    # Capture the entire numeric expression before validating its grouping and scale.
    # Scan numeric runs once, even in long documents without currency markers.
    number = r"[+-]?[0-9]+(?:[.,'’\u00a0\u202f \t]+[0-9]+)*"
    content = IBAN_PATTERN.sub(" IBAN ", content)
    for match in re.finditer(number, content):
        left, right = match.span()
        while left and content[left - 1] in " \t\u00a0\u202f":
            left -= 1
        while right < len(content) and content[right] in " \t\u00a0\u202f":
            right += 1
        before = content[max(0, left - 3) : left].upper()
        after = content[right : right + 3].upper()
        if not (before.endswith("€") or before == "EUR" or after.startswith("€") or after == "EUR"):
            continue
        raw = match.group()
        start, end = match.span()
        line_end = content.find("\n", end)
        line = content[content.rfind("\n", 0, start) + 1 : line_end if line_end >= 0 else None]
        is_total = bool(TOTAL_LINE.search(line))
        try:
            if (start and content[start - 1] in ".,−") or (
                end < len(content) and content[end].isalnum() and after != "EUR"
            ):
                raise BankError(422, "invoice", "Check the complete invoice amount and currency.")
            if not re.fullmatch(
                r"(?:[0-9]+|[0-9]{1,3}(?:[ \u00a0\u202f][0-9]{3})+)(?:[.,][0-9]{1,2})?", raw
            ):
                raise BankError(422, "invoice", "Check the complete invoice amount and currency.")
            minor = euros_to_minor("".join(raw.split()))
        except BankError as failure:
            error = error or failure
            total_error = total_error or is_total
            continue
        amounts.add(minor)
        if is_total:
            totals.add(minor)
    if totals and len(amounts) > 1:
        if total_error:
            raise error or BankError(422, "invoice", "Check the complete invoice amount.")
        amounts = totals
    elif error:
        raise error
    if len(ibans) != 1 or len(amounts) != 1:
        raise BankError(
            422,
            "invoice",
            "The invoice needs one unambiguous beneficiary IBAN and EUR amount. No payment was prepared.",
        )
    minor = amounts.pop()
    return ibans.pop(), f"{minor // 100}.{minor % 100:02d}"
