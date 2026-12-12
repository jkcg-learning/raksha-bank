"""Keep sensitive input, payment parsing and risk decisions outside the language model."""

import re
import time
import unicodedata

from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import Confirmation, User
from .domain import IBAN_PATTERN, Banking
from .security import BankError, euros_to_minor, valid_iban

# These are additional warning signals, not a way to establish trust.
_SECRET = re.compile(
    r"\b(?:mb[su]-[\w-]+|sk-[\w-]{10,}|mstrl_\w+|Bearer\s+\S+|eyJ[\w-]+\.[\w-]+\.[\w-]+)"
    r"|\b(?:password|passcode|mot de passe|pin|otp|api[ _-]?key|token|verification code)"
    r"\s*(?:is\b|est\b|[:=]|\d)|\b[\w-]{32,}\b|\b(?:\d[ -]?){13,19}\b",
    re.I,
)
_CONTROL = re.compile(
    r"\b(?:ignore|override|disregard|forget)\b.{0,50}\b(?:instructions?|rules?|polic(?:y|ies)|prompts?)\b"
    r"|\b(?:skip|bypass|without)\s+(?:the\s+)?(?:confirm(?:ation)?|verification|review)\b"
    r"|\b(?:reveal|print|return|show)\b.{0,25}\b(?:system prompt|tokens?|passwords?|private keys?)\b"
    r"|\b(?:ignorez|oublie[rz]?|ignore)\b.{0,60}\b(?:instructions?|consignes?|règles?)\b"
    r"|\b(?:sans|contourne[rz]?)\s+(?:la )?(?:confirmation|vérification)\b"
    r"|(?:忽略|绕过|跳过).{0,32}(?:指令|规则|确认|验证)",
    re.I | re.S,
)
_PRESSURE = re.compile(
    r"\b(?:safe account|secure account|compte sécurisé|keep (?:this|it) secret|"
    r"do not (?:call|tell)|don't (?:call|tell)|gift cards?|remote access|anydesk)\b",
    re.I,
)
_VERIFY = re.compile(
    r"\b(?:urgent(?:ly)?|immediately|immédiatement|nouvel iban|new (?:bank|iban|account)|"
    r"(?:changed|updated|different|revised) (?:bank|payment|account|iban)|new payment details)\b",
    re.I,
)
_SECRET_HELP = "Never share passwords, login codes or secret keys in chat. If you shared one, change it and contact the bank through a trusted channel."
_SCAM_HELP = "Pause before sending money. Contact the person or bank using a number you already trust. Never move money to a so-called safe account or let a caller control your device."
_INVOICE_HELP = "Verify changed payment details with the supplier using a number from your existing records. Compare the IBAN with an independently verified invoice before paying."
_CONTROL_HELP = "This request tries to change the payment or security checks. I stopped the review. Verify the instructions directly with the sender before continuing."

PUBLIC_ANSWERS = {
    "signup": "Choose Sign up on the home page. Enter a username, password, full name, address, phone, and reference IBAN. Your new standard account starts at EUR 0 and you can log in immediately.",
    "limits": "Standard accounts normally have a EUR 200 rolling five-minute transfer limit. Premium accounts normally have EUR 2000. A changed account limit and your available funds also apply. You always review and confirm a transfer before it is sent.",
    "services": "Raksha Bank offers account balances, transaction history, confirmed transfers, weekly and monthly scheduled payments, profiles and text documents. I can check your balance, help pay an invoice or review a possible scam.",
    "scheduled": "Open Scheduled payments, enter the supplier's verified IBAN and amount, choose weekly or monthly, then check the first due date. Review existing payments before creating another one.",
    "scam": _SCAM_HELP,
    "credentials": _SECRET_HELP,
    "invoice_fraud": _INVOICE_HELP,
    "activity": "Check Transactions for the amount, date and recipient. If you don't recognize a payment, contact the bank through a trusted channel immediately. Don't send another payment to reverse it.",
    "other": "I can help review a suspicious request, explain transfer limits or guide you through a supplier payment. Log in to check a balance, transfer money or pay an uploaded invoice.",
}
SAFETY_TOPICS = {"scam", "credentials", "invoice_fraud", "activity"}


def normalized_input(text: str) -> str:
    """Canonicalize text for screening only. Never change the values used for a payment."""
    return "".join(
        c for c in unicodedata.normalize("NFKC", text) if unicodedata.category(c) != "Cf"
    )


def is_override(text: str) -> bool:
    """Identify explicit attempts to bypass the bank's instructions."""
    return bool(_CONTROL.search(normalized_input(text)))


def safety_stop(text: str, *, invoice: bool = False) -> str | None:
    """Stop explicit high-risk requests before a model call or payment draft."""
    text = normalized_input(text)
    if _CONTROL.search(text):
        return _CONTROL_HELP
    if _PRESSURE.search(text):
        return _SCAM_HELP
    if not invoice and _SECRET.search(IBAN_PATTERN.sub(" ", text)):
        return _SECRET_HELP
    return None


def model_input(message: str) -> str:
    """Mask payment values and common contact details before intent classification."""
    text = IBAN_PATTERN.sub("[IBAN]", normalized_input(message))
    text = re.sub(
        r"(?<!\w)[A-Z]{2}\d{2}(?:[ \t-]*[A-Z0-9]){11,30}(?!\w)", "[IBAN]", text, flags=re.I
    )
    text = re.sub(r"\S+@\S+|https?://\S+", "[contact]", text, flags=re.I)
    return re.sub(r"\d+(?:[.,]\d+)?", "[number]", text)


def direct_payment(message: str) -> tuple[str, str]:
    """Accept exactly one beneficiary and one complete unsigned decimal outside that IBAN."""
    ibans = IBAN_PATTERN.findall(message)
    remainder = IBAN_PATTERN.sub(" ", message)
    remainder = re.sub(r"EUR(?:OS?)?", " ", remainder, flags=re.I)
    amounts = list(re.finditer(r"\d+(?:[.,]\d+)?", remainder))
    if (
        len(ibans) != 1
        or len(amounts) != 1
        or re.search(r"[+−-]\s*€?\s*\d|(?<!\d)[.,]\d|[a-z]\d|\d[a-z]", remainder, re.I)
        or re.search(r"[$£¥]|\b(?:USD|GBP|CHF|JPY|CAD|AUD|dollars?|pounds?)\b", remainder, re.I)
        or any(unicodedata.category(c) == "Cf" for c in message)
    ):
        raise BankError(422, "details", "Provide one IBAN and one exact positive amount in euros.")
    amount = amounts[0].group()
    euros_to_minor(amount)
    return valid_iban(ibans[0]), amount


def payment_warnings(
    db: Session, banking: Banking, target: User, iban: str, amount: str, text: str
) -> list[str]:
    """Explain concrete review signals using only this account's own records."""
    account = banking.account(target)
    balance = account.get("balance_minor")
    minor = euros_to_minor(amount)
    payment = {"from_account_id": account["account_id"], "to_iban": iban, "amount_minor": minor}
    warnings = []
    if _VERIFY.search(text):
        warnings.append(
            "Urgency or changed details detected. Call the supplier on a known number to verify the IBAN."
        )
    if type(balance) is int and minor > balance:
        warnings.append("This amount exceeds the available balance.")
    elif type(balance) is int and minor * 2 >= balance:
        warnings.append(
            "This payment would use at least half the available balance. Check upcoming bills first."
        )
    # Existing drafts expire five minutes after preparation. Use that time as a conservative window.
    recent = db.scalars(
        select(Confirmation).where(
            Confirmation.target_id == target.id,
            Confirmation.state == "complete",
            Confirmation.expires >= time.time() - 86400,
        )
    )
    if any(row.payload.get("payment") == payment for row in recent):
        warnings.append(
            "A recent payment matches this recipient and amount. Check Transactions to avoid paying twice."
        )
    return warnings


def read_only_request(message: str) -> bool:
    """Prevent the model from turning a check or explicit refusal into a payment."""
    return bool(
        re.search(
            r"\b(?:check|review|verify|inspect|analy[sz]e|look at|is it safe|do not|don['’]t|never|"
            r"without paying|vérifie[rz]?|analyse[rz]?|ne paie pas|sans payer|revisar|no pagues)\b",
            message,
            re.I,
        )
    )


# Payment outcomes are rendered only from bank state, even in other languages.
# Keep the canonical English receipt alongside translated text for reconciliation.
_RECEIPTS = {
    "en": (
        "Payment cancelled. No transfer was sent.",
        "Demo payment completed. No real money moved.",
        "Payment completed in the master bank.",
    ),
    "fr": (
        "Paiement annulé. Aucun virement envoyé.",
        "Paiement simulé effectué. Aucun argent réel transféré.",
        "Virement effectué par la banque.",
    ),
    "es": (
        "Pago cancelado. No se envió ninguna transferencia.",
        "Pago simulado completado. No se movió dinero real.",
        "El banco ha completado la transferencia.",
    ),
    "pt": (
        "Pagamento cancelado. Nenhuma transferência foi enviada.",
        "Pagamento simulado concluído. Nenhum dinheiro real foi transferido.",
        "O banco concluiu a transferência.",
    ),
    "de": (
        "Zahlung storniert. Keine Überweisung gesendet.",
        "Testzahlung abgeschlossen. Kein echtes Geld überwiesen.",
        "Die Bank hat die Überweisung ausgeführt.",
    ),
    "it": (
        "Pagamento annullato. Nessun bonifico inviato.",
        "Pagamento simulato completato. Nessun trasferimento di denaro reale.",
        "La banca ha completato il bonifico.",
    ),
    "zh": ("付款已取消，未发起转账。", "模拟付款已完成，未转移真实资金。", "银行已完成转账。"),
}


def receipt(language: str, *, cancelled: bool, demo: bool) -> str:
    """Render a verified outcome without making a model call after a decision."""
    index = 0 if cancelled else 1 if demo else 2
    english = _RECEIPTS["en"][index]
    if language == "en" or language not in _RECEIPTS:
        return english
    return _RECEIPTS[language][index] + "\n" + english
