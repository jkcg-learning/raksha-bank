"""Persist identities, encrypted tokens, sessions, and confirmation state."""

import time
from typing import Any

from sqlalchemy import JSON, Boolean, Float, ForeignKey, Integer, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from .config import settings


class Base(DeclarativeBase):
    """Define the application database schema."""


class User(Base):
    """Store local authentication and an encrypted master-bank identity."""

    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    display_name: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(20))
    password_hash: Mapped[str] = mapped_column(Text)
    encrypted_token: Mapped[str] = mapped_column(Text)
    original: Mapped[bool] = mapped_column(Boolean, default=False)


class BrowserSession(Base):
    """Bind an opaque browser session and CSRF secret to an optional user."""

    __tablename__ = "sessions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    csrf: Mapped[str] = mapped_column(String(64))
    expires: Mapped[float] = mapped_column(Float)
    messages: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    pending_id: Mapped[str | None] = mapped_column(String(64), nullable=True)


class Confirmation(Base):
    """Bind an immutable payment draft and idempotency key to its creator."""

    __tablename__ = "confirmations"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    session_id: Mapped[str] = mapped_column(String(64), index=True)
    actor_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    target_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    expires: Mapped[float] = mapped_column(Float)
    state: Mapped[str] = mapped_column(String(20), default="pending")
    result: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)


class RateWindow(Base):
    """Count requests in bounded windows without storing raw IP addresses."""

    __tablename__ = "rate_windows"
    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    count: Mapped[int] = mapped_column(Integer, default=0)
    expires: Mapped[float] = mapped_column(Float, default=lambda: time.time() + 60)


class LoginFailure(Base):
    """Track failed logins per keyed username hash for progressive delay, never lockout."""

    __tablename__ = "login_failures"
    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    failures: Mapped[int] = mapped_column(Integer, default=0)
    last_failure: Mapped[float] = mapped_column(Float, default=time.time)
    expires: Mapped[float] = mapped_column(Float, default=lambda: time.time() + 900)


class Meter(Base):
    """Reserve model-call budget atomically across processes."""

    __tablename__ = "model_meter"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    reserved_eur: Mapped[float] = mapped_column(Float, default=0)
    calls: Mapped[int] = mapped_column(Integer, default=0)


def build_engine(url: str) -> Any:
    """Create a database engine; SQLite is supported only for isolated tests."""
    # Hosted PostgreSQL (e.g. Railway) supplies postgresql://; use the installed psycopg 3 driver.
    if url.startswith(("postgres://", "postgresql://")):
        url = "postgresql+psycopg://" + url.split("://", 1)[1]
    kwargs: dict[str, Any] = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    return create_engine(url, **kwargs)


def make_session_factory() -> sessionmaker[Session]:
    """Create the configured application database session factory."""
    return sessionmaker(build_engine(settings().database_url), expire_on_commit=False)
