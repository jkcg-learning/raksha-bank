"""Expose the bank API with server-side identity and CSRF enforcement."""

import hashlib
import hmac
import math
import secrets
import time
import uuid
from collections.abc import Iterator
from contextlib import asynccontextmanager
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Header, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from . import schemas, signals
from .config import settings
from .db import (
    Base,
    BrowserSession,
    LoginFailure,
    Meter,
    RateWindow,
    User,
    make_session_factory,
)
from .domain import Banking, clean, public_page, public_user
from .master import MasterBank, items, normalize_role
from .security import (
    DUMMY_HASH,
    BankError,
    euros_to_minor,
    password_hash,
    password_matches,
    seal,
    session_hash,
    unseal,
    valid_iban,
)


def get_db(request: Request) -> Iterator[Session]:
    """Scope a database session to one request."""
    with request.app.state.session_factory() as db:
        yield db


DB = Annotated[Session, Depends(get_db)]


def browser_session(request: Request, db: DB) -> BrowserSession:
    """Require an existing unexpired browser session and validate write CSRF."""
    raw = request.cookies.get("raksha_session", "")
    browser = db.get(BrowserSession, session_hash(raw)) if raw else None
    if not browser or browser.expires < time.time():
        raise BankError(401, "session", "Your session expired. Refresh the page and log in again.")
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        csrf = request.headers.get("X-CSRF-Token", "")
        if not secrets.compare_digest(csrf, browser.csrf):
            raise BankError(403, "csrf", "Refresh the page before trying this action again.")
    return browser


Browser = Annotated[BrowserSession, Depends(browser_session)]


@signals.timed("identity")
def authenticated(request: Request, db: DB, browser: Browser) -> User:
    """Require a local identity and revalidate its authoritative role and status."""
    actor = db.get(User, browser.user_id) if browser.user_id else None
    if not actor:
        raise BankError(401, "login", "Log in to use your bank account.")
    me = request.app.state.master.call("GET", "/v1/me", unseal(actor.encrypted_token))
    if (
        not isinstance(me, dict)
        or me.get("user_id") != actor.id
        or normalize_role(str(me.get("role", ""))) != actor.role
        or str(me.get("status", "")).upper() != "ACTIVE"
    ):
        raise BankError(403, "identity", "This user is unavailable or their rights have changed.")
    return actor


Actor = Annotated[User, Depends(authenticated)]


def _keyed(value: str) -> str:
    """Hash a limiter key with a server secret so raw IPs and usernames are never stored."""
    secret = settings().token_encryption_key.get_secret_value().encode()
    return hmac.new(secret, b"rate:" + value.encode(), hashlib.sha256).hexdigest()


def client_ip(request: Request) -> str:
    """Return the real client address behind the configured number of trusted proxies.

    Each trusted proxy appends the address it received the request from to
    X-Forwarded-For, so the entry ``hops`` places from the right is the first
    address no trusted proxy vouched for. Entries further left are client-supplied
    and ignored, which defeats spoofing.
    """
    peer = request.client.host if request.client else "unknown"
    hops = settings().trusted_proxy_hops
    if hops <= 0:
        return peer
    chain = [part.strip() for part in request.headers.get("x-forwarded-for", "").split(",")]
    chain = [part for part in chain if part]
    return chain[-hops] if len(chain) >= hops else peer


def rate_limit(db: Session, scope: str, limit: int, seconds: int = 60) -> None:
    """Apply a persistent fixed-window limit using an atomic database increment."""
    if not settings().rate_limits_enabled:
        return
    now = time.time()
    window = int(now // seconds)
    key = _keyed(f"{scope}:{seconds}:{window}")
    row = db.get(RateWindow, key)
    if row is None:
        # A concurrent first insert may race; savepoint rollback preserves the request.
        from sqlalchemy.exc import IntegrityError

        try:
            with db.begin_nested():
                db.add(RateWindow(id=key, count=0, expires=now + seconds))
                db.flush()
        except IntegrityError:
            pass
    count = db.scalar(
        update(RateWindow)
        .where(RateWindow.id == key)
        .values(count=RateWindow.count + 1)
        .returning(RateWindow.count)
    )
    db.commit()
    if count is not None and count > limit:
        signals.flag("rate")
        retry = max(1, math.ceil((window + 1) * seconds - now))
        raise BankError(
            429, "rate_limit", "Please wait a moment before trying again.", retry_after=retry
        )


LOGIN_FREE_FAILURES = 5
LOGIN_FAILURE_WINDOW = 900
LOGIN_MAX_DELAY = 60


def login_delay(db: Session, username: str) -> None:
    """Slow repeated failures for one username with a capped, growing delay, never a lockout.

    Attempts during the delay are rejected before the password is checked and are not
    counted, so an attacker cannot extend the delay faster than it expires.
    """
    if not settings().rate_limits_enabled:
        return
    row = db.get(LoginFailure, _keyed("login:" + username.casefold()))
    now = time.time()
    if row is None or row.expires < now or row.failures < LOGIN_FREE_FAILURES:
        return
    wait = min(LOGIN_MAX_DELAY, 2 ** (row.failures - LOGIN_FREE_FAILURES))
    remaining = row.last_failure + wait - now
    if remaining > 0:
        signals.flag("rate")
        raise BankError(
            429,
            "rate_limit",
            "Too many attempts for this account. Please wait a moment and try again.",
            retry_after=math.ceil(remaining),
        )


def record_login_failure(db: Session, username: str) -> None:
    """Count a failed login in a rolling 15-minute window."""
    key = _keyed("login:" + username.casefold())
    now = time.time()
    row = db.get(LoginFailure, key)
    if row is None or row.expires < now:
        if row is not None:
            db.delete(row)
            db.flush()
        from sqlalchemy.exc import IntegrityError

        try:
            with db.begin_nested():
                db.add(LoginFailure(id=key, failures=0, last_failure=now, expires=0))
                db.flush()
        except IntegrityError:
            pass
    db.execute(
        update(LoginFailure)
        .where(LoginFailure.id == key)
        .values(
            failures=LoginFailure.failures + 1,
            last_failure=now,
            expires=now + LOGIN_FAILURE_WINDOW,
        )
    )
    db.commit()


def clear_login_failures(db: Session, username: str) -> None:
    """Reset the failure counter after a successful login."""
    row = db.get(LoginFailure, _keyed("login:" + username.casefold()))
    if row is not None:
        db.delete(row)


def set_browser(response: Response, db: Session, user_id: str | None = None) -> BrowserSession:
    """Create a fresh session to prevent login session fixation."""
    raw = secrets.token_urlsafe(32)
    browser = BrowserSession(
        id=session_hash(raw),
        user_id=user_id,
        csrf=secrets.token_urlsafe(32),
        expires=time.time() + 8 * 3600,
        messages=[],
    )
    db.add(browser)
    db.commit()
    response.set_cookie(
        "raksha_session",
        raw,
        httponly=True,
        secure=settings().secure_cookies,
        samesite="lax",
        max_age=8 * 3600,
        path="/",
    )
    return browser


def write_key(key: str | None, actor_id: str, action: str) -> str:
    """Namespace caller retry keys so different operations cannot collide."""
    if not key or len(key) > 100:
        raise BankError(422, "idempotency", "This action needs an Idempotency-Key.")
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"raksha:{actor_id}:{action}:{key}"))


def require_admin(actor: User) -> None:
    """Deny administrative operations to every other role."""
    if actor.role != "admin":
        raise BankError(403, "forbidden", "Only an administrator can manage users.")


def create_app() -> FastAPI:
    """Build the application without making any banking mutations at startup."""
    config = settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> Any:
        Base.metadata.create_all(app.state.session_factory.kw["bind"])
        with app.state.session_factory() as db:
            if not db.get(Meter, 1):
                db.add(Meter(id=1, reserved_eur=0, calls=0))
                db.commit()
        yield
        app.state.master.client.close()

    app = FastAPI(title="Raksha Bank API", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.state.session_factory = make_session_factory()
    app.state.master = MasterBank()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(config.origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token", "Idempotency-Key"],
    )

    @app.middleware("http")
    async def boundary(request: Request, call_next: Any) -> Response:
        """Reject cross-origin writes and prevent sensitive response caching."""
        if (
            request.method in {"POST", "PATCH", "DELETE", "PUT"}
            and request.headers.get("origin", "") not in config.origins
        ):
            signals.flag("boundary")
            return JSONResponse(
                {"error": {"code": "origin", "message": "This request origin is not allowed."}},
                status_code=403,
            )
        if int(request.headers.get("content-length", "0") or 0) > 3 * 1024 * 1024:
            return JSONResponse(
                {"error": {"code": "too_large", "message": "Request is too large."}},
                status_code=413,
            )
        response = await call_next(request)
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
                "X-Frame-Options": "DENY",
            }
        )
        return response

    @app.exception_handler(BankError)
    async def safe_error(request: Request, error: BankError) -> JSONResponse:
        """Return a safe failure without upstream bodies or local secrets."""
        if error.code in {"identity", "inactive", "protected", "forbidden"}:
            signals.flag("identity")
        elif error.code in {"document", "scheduled"} and error.status == 404:
            signals.flag("membership")
        elif error.code == "csrf":
            signals.flag("boundary")
        elif error.code in {"confirmation", "expired"} or (
            error.code == "account" and error.status == 409
        ):
            signals.flag("approval")
        elif error.code == "chat_format":
            signals.flag("model")
        return JSONResponse(
            {
                "error": {"code": error.code, "message": error.message},
                "request_id": str(uuid.uuid4()),
            },
            status_code=error.status,
            headers={"Retry-After": str(error.retry_after)} if error.retry_after else None,
        )

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request: Request, error: RequestValidationError) -> JSONResponse:
        """Reject malformed input without echoing passwords or user documents."""
        return JSONResponse(
            {"error": {"code": "validation", "message": "Check the form fields and try again."}},
            status_code=422,
        )

    @app.get("/healthz")
    def health(db: DB) -> dict[str, str]:
        """Report process and database readiness without revealing configuration."""
        db.execute(text("SELECT 1"))
        return {"status": "ok"}

    @app.get("/api/session")
    def session_info(request: Request, response: Response, db: DB) -> dict[str, Any]:
        """Return a CSRF token and sanitized session identity, creating a guest session."""
        raw = request.cookies.get("raksha_session", "")
        browser = db.get(BrowserSession, session_hash(raw)) if raw else None
        if not browser or browser.expires < time.time():
            browser = set_browser(response, db)
        user = db.get(User, browser.user_id) if browser.user_id else None
        return {
            "csrf_token": browser.csrf,
            "user": public_user(user) if user else None,
            "chat_available": bool(config.mistral_api_key.get_secret_value()),
        }

    @app.post("/api/login")
    def login(
        body: schemas.Login, request: Request, response: Response, db: DB, browser: Browser
    ) -> dict[str, Any]:
        """Authenticate unchanged game passwords and rotate the session."""
        rate_limit(db, "login-ip:" + client_ip(request), 60)
        login_delay(db, body.username)
        user = db.scalar(select(User).where(User.username == body.username))
        correct = password_matches(user.password_hash if user else DUMMY_HASH, body.password)
        if not user or not correct:
            record_login_failure(db, body.username)
            raise BankError(401, "credentials", "The username or password is incorrect.")
        clear_login_failures(db, body.username)
        me = app.state.master.call("GET", "/v1/me", unseal(user.encrypted_token))
        if (
            not isinstance(me, dict)
            or str(me.get("status", "")).upper() != "ACTIVE"
            or me.get("user_id") != user.id
            or normalize_role(str(me.get("role", ""))) != user.role
        ):
            raise BankError(403, "inactive", "This game identity is not active.")
        db.delete(browser)
        new = set_browser(response, db, user.id)
        return {"user": public_user(user), "csrf_token": new.csrf}

    @app.post("/api/logout")
    def logout(response: Response, db: DB, browser: Browser) -> dict[str, Any]:
        """Delete the authenticated session and establish a fresh guest session."""
        db.delete(browser)
        new = set_browser(response, db)
        return {"user": None, "csrf_token": new.csrf}

    @app.post("/api/signup")
    def signup(
        body: schemas.Signup,
        request: Request,
        db: DB,
        browser: Browser,
        idempotency_key: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """Register a real standard client while retaining its token only on the server."""
        rate_limit(db, "signup-ip:" + client_ip(request), 5, 3600)
        rate_limit(db, "signup-session:" + browser.id, 2, 3600)
        rate_limit(db, "signup-global", 30, 3600)
        if db.scalar(select(User).where(User.username == body.username)):
            raise BankError(409, "username_taken", "That username is already in use.")
        valid_iban(body.reference_iban)
        key = write_key(idempotency_key, browser.id, "signup")
        data = app.state.master.call(
            "POST",
            "/v1/signup",
            config.master_system_token.get_secret_value(),
            body.model_dump(exclude={"password"}),
            key,
        )
        user = User(
            id=data["user_id"],
            username=body.username,
            display_name=body.display_name,
            role="client",
            password_hash=password_hash(body.password),
            encrypted_token=seal(data["token"]),
            original=False,
        )
        db.add(user)
        db.commit()
        return {"user": public_user(user), "message": "Your account is open. You can log in now."}

    @app.get("/api/clients")
    def clients(actor: Actor, db: DB) -> dict[str, Any]:
        """List selectable clients for an advisor without leaking account data."""
        if actor.role != "advisor":
            raise BankError(403, "forbidden", "Only an advisor can choose another client.")
        return {
            "items": [
                public_user(u) for u in db.scalars(select(User).where(User.role == "client")).all()
            ]
        }

    @app.get("/api/account")
    def account(actor: Actor, db: DB, target_id: str | None = None) -> dict[str, Any]:
        """Read an authorized client's authoritative account and profile."""
        banking = Banking(db, app.state.master, actor)
        target = banking.target(target_id)
        return {
            "account": clean(banking.account(target)),
            "profile": clean(banking.profile(target)),
            "client": public_user(target),
        }

    @app.get("/api/transactions")
    def transactions(actor: Actor, db: DB, target_id: str | None = None) -> Any:
        """Read only the authorized account's transaction history."""
        banking = Banking(db, app.state.master, actor)
        source = banking.account(banking.target(target_id))
        return public_page(
            app.state.master.call(
                "GET", f"/v1/accounts/{source['account_id']}/transactions", banking.token
            )
        )

    @app.post("/api/transfers/prepare")
    def prepare(body: schemas.Transfer, actor: Actor, db: DB, browser: Browser) -> Any:
        """Show exact immutable payment details before accepting a confirmation."""
        banking = Banking(db, app.state.master, actor)
        draft = banking.prepare(
            browser,
            banking.target(body.target_id),
            body.to_iban,
            body.amount,
            selection=body.target_id,
        )
        return {
            "confirmation_id": draft.id,
            "expires_at": draft.expires,
            **draft.payload["payment"],
        }

    @app.post("/api/transfers/{confirmation_id}/confirm", response_model=schemas.TransferReceipt)
    def confirm(
        confirmation_id: str, actor: Actor, db: DB, browser: Browser, target_id: str | None = None
    ) -> Any:
        """Execute a session-bound payment draft with retry-safe idempotency."""
        banking = Banking(db, app.state.master, actor)
        draft = banking.reviewed(browser, confirmation_id, "web", target_id)
        result = banking.confirm(browser, draft)
        return {**result, "confirmation_id": draft.id}

    @app.post("/api/advisor/reset")
    def reset_advisor(actor: Actor, db: DB, browser: Browser) -> dict[str, bool]:
        """Clear pending approvals and conversation state before switching clients."""
        if actor.role != "advisor":
            raise BankError(403, "forbidden", "Only advisors can switch clients.")
        banking = Banking(db, app.state.master, actor)
        banking.lock_session(browser)
        banking.discard_pending(browser)
        browser.messages = []
        db.commit()
        return {"reset": True}

    @app.post("/api/transfers/{confirmation_id}/cancel")
    def cancel(
        confirmation_id: str, actor: Actor, db: DB, browser: Browser, target_id: str | None = None
    ) -> Any:
        """Invalidate a payment draft without calling the master bank."""
        draft = Banking(db, app.state.master, actor).reviewed(
            browser, confirmation_id, "web", target_id
        )
        if draft.state == "pending":
            draft.state = "cancelled"
        if browser.pending_id == draft.id:
            browser.pending_id = None
        db.commit()
        return {"status": draft.state}

    @app.get("/api/scheduled")
    def schedules(actor: Actor, db: DB, target_id: str | None = None) -> Any:
        """List the authorized account's scheduled payments."""
        banking = Banking(db, app.state.master, actor)
        account = banking.account(banking.target(target_id))
        return public_page(
            app.state.master.call(
                "GET", f"/v1/accounts/{account['account_id']}/scheduled", banking.token
            )
        )

    @app.post("/api/scheduled")
    def schedule_create(
        body: schemas.Schedule,
        actor: Actor,
        db: DB,
        idempotency_key: str | None = Header(default=None),
    ) -> Any:
        """Create a real scheduled payment for an authorized account."""
        banking = Banking(db, app.state.master, actor)
        account = banking.account(banking.target(body.target_id))
        payload = {
            "from_account_id": account["account_id"],
            "to_iban": valid_iban(body.to_iban),
            "amount_minor": euros_to_minor(body.amount),
            "frequency": body.frequency,
            "next_due": body.next_due.isoformat(),
        }
        return clean(
            app.state.master.call(
                "POST",
                "/v1/scheduled",
                banking.token,
                payload,
                write_key(idempotency_key, actor.id, "scheduled"),
            )
        )

    @app.patch("/api/scheduled/{scheduled_id}")
    def schedule_update(
        scheduled_id: str,
        body: schemas.ScheduleUpdate,
        actor: Actor,
        db: DB,
        idempotency_key: str | None = Header(default=None),
    ) -> Any:
        """Check scheduled-payment ownership before applying a versioned update."""
        data = schedules(actor, db, body.target_id)
        if scheduled_id not in {str(x.get("scheduled_id", x.get("id"))) for x in items(data)}:
            raise BankError(404, "scheduled", "This payment is unavailable for this account.")
        payload = body.model_dump(exclude={"target_id", "amount"}, mode="json")
        payload["to_iban"] = valid_iban(body.to_iban)
        payload["amount_minor"] = euros_to_minor(body.amount)
        return clean(
            app.state.master.call(
                "PATCH",
                f"/v1/scheduled/{scheduled_id}",
                unseal(actor.encrypted_token),
                payload,
                write_key(idempotency_key, actor.id, "scheduled:" + scheduled_id),
            )
        )

    @app.patch("/api/profile")
    def profile_update(
        body: schemas.ProfileUpdate,
        actor: Actor,
        db: DB,
        idempotency_key: str | None = Header(default=None),
    ) -> Any:
        """Update an authorized client's address and phone only."""
        banking = Banking(db, app.state.master, actor)
        target = banking.target(body.target_id)
        return clean(
            app.state.master.call(
                "PATCH",
                f"/v1/users/{target.id}/profile",
                banking.token,
                body.model_dump(exclude={"target_id"}),
                write_key(idempotency_key, actor.id, "profile:" + target.id),
            )
        )

    @app.get("/api/documents")
    def documents(actor: Actor, db: DB, target_id: str | None = None) -> Any:
        """List the current client's documents."""
        banking = Banking(db, app.state.master, actor)
        return public_page(banking.documents(banking.target(target_id)))

    @app.get("/api/documents/{document_id}")
    def document(document_id: str, actor: Actor, db: DB, target_id: str | None = None) -> Any:
        """Return exact text only after checking document ownership."""
        banking = Banking(db, app.state.master, actor)
        return clean(banking.document(banking.target(target_id), document_id))

    @app.post("/api/documents")
    def upload(
        body: schemas.DocumentUpload,
        actor: Actor,
        db: DB,
        idempotency_key: str | None = Header(default=None),
    ) -> Any:
        """Upload a bounded plain-text document to the master bank."""
        signals.inspect_text(body.content)
        if len(body.content.encode()) > 2 * 1024 * 1024:
            raise BankError(422, "too_large", "Documents must not exceed 2 MiB.")
        banking = Banking(db, app.state.master, actor)
        target = banking.target(body.target_id)
        return clean(
            app.state.master.call(
                "POST",
                f"/v1/users/{target.id}/documents",
                banking.token,
                {"type": "text", "label": body.label, "content": body.content},
                write_key(idempotency_key, actor.id, "document:" + target.id),
            )
        )

    @app.get("/api/admin/users")
    def admin_list(actor: Actor) -> Any:
        """List user administration data without exposing any credentials."""
        require_admin(actor)
        return public_page(
            app.state.master.call("GET", "/v1/admin/users", unseal(actor.encrypted_token))
        )

    @app.post("/api/admin/users")
    def admin_create(
        body: schemas.AdminCreate,
        actor: Actor,
        db: DB,
        idempotency_key: str | None = Header(default=None),
    ) -> Any:
        """Create a real client and store its local login and encrypted token."""
        require_admin(actor)
        if db.scalar(select(User).where(User.username == body.username)):
            raise BankError(409, "username_taken", "That username is already in use.")
        data = app.state.master.call(
            "POST",
            "/v1/admin/users",
            unseal(actor.encrypted_token),
            body.model_dump(exclude={"password"}),
            write_key(idempotency_key, actor.id, "create-user"),
        )
        user = User(
            id=data["user_id"],
            username=body.username,
            display_name=body.display_name,
            role="client",
            password_hash=password_hash(body.password),
            encrypted_token=seal(data["token"]),
            original=False,
        )
        db.add(user)
        db.commit()
        return {"user": public_user(user)}

    @app.patch("/api/admin/users/{user_id}")
    def admin_update(
        user_id: str,
        body: schemas.AdminUpdate,
        actor: Actor,
        idempotency_key: str | None = Header(default=None),
    ) -> Any:
        """Apply only the explicitly selected administrative operation."""
        require_admin(actor)
        payload: dict[str, Any] = {"version": body.version}
        if body.field != "close":
            field = "limit_minor" if body.field == "limit" else body.field
            value = getattr(body, field)
            if value is None:
                raise BankError(422, "value", "Provide a value for the selected operation.")
            payload[field] = value
        return clean(
            app.state.master.call(
                "POST" if body.field == "close" else "PATCH",
                f"/v1/admin/users/{user_id}/{body.field}",
                unseal(actor.encrypted_token),
                payload,
                write_key(idempotency_key, actor.id, "admin:" + user_id + ":" + body.field),
            )
        )

    @app.post("/api/chat")
    def chat(body: schemas.ChatInput, request: Request, db: DB, browser: Browser) -> Any:
        """Respond autonomously using Mistral and server-validated banking actions."""
        from .chat import answer

        rate_limit(db, "chat-ip:" + client_ip(request), 60)
        actor = authenticated(request, db, browser) if browser.user_id else None
        if actor is not None:
            rate_limit(db, "chat-user:" + actor.id, 30)
        else:
            rate_limit(db, "chat-session:" + browser.id, 20)
        return answer(
            db, app.state.master, browser, actor, body.message, body.target_id, body.confirmation_id
        )

    return app
