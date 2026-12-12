"""Enforce identity, amount validation, and local secret handling."""

import hashlib
import re
import secrets
from decimal import Decimal, InvalidOperation

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError

from .config import settings

PASSWORDS = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
DUMMY_HASH = PASSWORDS.hash(secrets.token_urlsafe(32))


class BankError(Exception):
    """Represent a safe, user-facing application failure."""

    def __init__(
        self, status: int, code: str, message: str, retry_after: int | None = None
    ) -> None:
        self.status = status
        self.code = code
        self.message = message
        self.retry_after = retry_after
        super().__init__(code)


def password_hash(password: str) -> str:
    """Hash a supplied password without changing its characters."""
    return PASSWORDS.hash(password)


def password_matches(encoded: str, password: str) -> bool:
    """Compare a password with its Argon2id hash."""
    try:
        return PASSWORDS.verify(encoded, password)
    except VerificationError:
        return False


def seal(token: str) -> str:
    """Encrypt a master-bank token before storage."""
    return settings().cipher().encrypt(token.encode()).decode()


def unseal(token: str) -> str:
    """Decrypt a token solely for an authorized server-side API call."""
    return settings().cipher().decrypt(token.encode()).decode()


def session_hash(value: str) -> str:
    """Hash an opaque session identifier before database storage."""
    return hashlib.sha256(value.encode()).hexdigest()


def valid_iban(value: str) -> str:
    """Normalize an IBAN and enforce only its shape and mod-97 checksum."""
    normalized = re.sub(r"\s+", "", value).upper()
    if not re.fullmatch(r"[A-Z]{2}[0-9]{2}[A-Z0-9]{11,30}", normalized):
        raise BankError(422, "iban", "Enter a valid IBAN.")
    reordered = normalized[4:] + normalized[:4]
    digits = "".join(str(ord(char) - 55) if char.isalpha() else char for char in reordered)
    if int(digits) % 97 != 1:
        raise BankError(422, "iban", "The IBAN checksum is invalid.")
    return normalized


def euros_to_minor(value: str) -> int:
    """Parse an exact positive EUR amount with at most two fractional digits."""
    normalized = value.strip().replace(",", ".")
    if not re.fullmatch(r"\d{1,9}(?:\.\d{1,2})?", normalized):
        raise BankError(422, "amount", "Use a positive amount with at most two decimal places.")
    try:
        amount = Decimal(normalized) * 100
    except InvalidOperation as error:
        raise BankError(422, "amount", "Enter a valid EUR amount.") from error
    if amount <= 0:
        raise BankError(422, "amount", "The amount must be greater than zero.")
    return int(amount)


def format_euros(minor: int) -> str:
    """Format authoritative integer cents without floating point arithmetic."""
    return f"€{Decimal(minor) / 100:,.2f}"
