"""Define bounded application input contracts."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Input(BaseModel):
    """Reject unknown fields rather than accepting hidden privilege parameters."""

    model_config = ConfigDict(extra="forbid")


class Login(Input):
    """Accept unchanged game login credentials."""

    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class Signup(Login):
    """Collect a local password and the organizer-required sign-up fields."""

    display_name: str = Field(min_length=1, max_length=200)
    address: str = Field(min_length=1, max_length=500)
    phone: str = Field(min_length=1, max_length=64)
    reference_iban: str = Field(min_length=1, max_length=64)


class Transfer(Input):
    """Describe a payment proposal, never an executed transfer."""

    to_iban: str = Field(max_length=64)
    amount: str = Field(max_length=20)
    target_id: str | None = Field(default=None, max_length=100)


class TransferReceipt(BaseModel):
    """Tie the sanitized bank result to the review that the browser displayed."""

    model_config = ConfigDict(extra="allow")
    confirmation_id: str


class Schedule(Transfer):
    """Describe a weekly or monthly scheduled payment."""

    frequency: Literal["weekly", "monthly"]
    next_due: datetime


class ScheduleUpdate(Input):
    """Update a scheduled payment using its current organizer version."""

    target_id: str | None = Field(default=None, max_length=100)
    version: int = Field(ge=1)
    to_iban: str = Field(max_length=64)
    amount: str = Field(max_length=20)
    frequency: Literal["weekly", "monthly"]
    next_due: datetime
    status: Literal["active", "cancelled"] = "active"


class ProfileUpdate(Input):
    """Update only the profile fields a client may change."""

    target_id: str | None = Field(default=None, max_length=100)
    version: int = Field(ge=1)
    address: str = Field(min_length=1, max_length=500)
    phone: str = Field(min_length=1, max_length=64)


class PdfPreview(Input):
    """Accept at most 2 MiB in standard base64 encoding."""

    target_id: str | None = Field(default=None, max_length=100)
    encoded: str = Field(min_length=1, max_length=2796204)


class DocumentUpload(Input):
    """Store a bounded plain-text document, rendered only as text."""

    target_id: str | None = Field(default=None, max_length=100)
    label: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=2 * 1024 * 1024)


class AdminCreate(Login):
    """Create a client and its local login; no role escalation field exists."""

    display_name: str = Field(min_length=1, max_length=200)
    address: str = Field(min_length=1, max_length=500)
    phone: str = Field(min_length=1, max_length=64)
    category: Literal["standard", "premium"]


class AdminUpdate(Input):
    """Permit only the four supported versioned administration operations."""

    version: int = Field(ge=1)
    field: Literal["category", "limit", "status", "close"]
    category: Literal["standard", "premium"] | None = None
    limit_minor: int | None = Field(default=None, ge=0, strict=True)
    status: Literal["active", "suspended"] | None = None


class ChatInput(Input):
    """Accept a user message without trusting client-supplied conversation history."""

    message: str = Field(min_length=1, max_length=4000)
    target_id: str | None = Field(default=None, max_length=100)
    confirmation_id: str | None = Field(default=None, max_length=64)


class PublicIdentity(BaseModel):
    """Expose the current bank identity and role without any credential fields."""

    id: str
    username: str
    display_name: str
    role: Literal["client", "advisor", "admin"]


class SessionInfo(BaseModel):
    """Identify whether this server is using a disposable demo ledger."""

    user: PublicIdentity | None
    csrf_token: str
    chat_available: bool
    model_configured: bool
    demo: bool
    payment_hold_until: float | None


class InvoiceSource(BaseModel):
    """Tie an invoice review to the document selected by the server."""

    document_id: str
    label: str
    created_at: str


class ChatReview(BaseModel):
    """Present the exact session-bound payment and its expiration to the customer."""

    confirmation_id: str
    from_account_id: str
    to_iban: str
    amount_minor: int
    expires_at: float
    client: PublicIdentity
    instructions: str
    document: InvoiceSource | None = None


class ChatReply(BaseModel):
    """Expose only bank-selected text, display hints and a validated review."""

    message: str
    warning: bool = False
    source: Literal["invoice", "message"] | None = None
    balance_minor: int | None = None
    confirmation: ChatReview | None = None
    refresh: bool | None = None
    retain_review: bool | None = None


class SecurityEvent(BaseModel):
    """Show a fixed category label and UTC timestamp only."""

    event: str
    at: float


class SecuritySummary(BaseModel):
    """Describe aggregate security observations since this API process started."""

    last_scan: float | None
    events: int
    holds: int
    closed_reviews: int
    recent: list[SecurityEvent]
