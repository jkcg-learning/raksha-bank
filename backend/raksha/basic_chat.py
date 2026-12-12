"""Bank-owned replies and conservative intent matching when inference is offline."""

import re
import unicodedata

from .chat_policy import PUBLIC_ANSWERS
from .domain import IBAN_PATTERN

LOGIN = "Please log in to access an account. You can open an account using Sign up."
BALANCE = "Your available balance"
CLIENT_HELP = "Try “What is my balance?” or “Check my latest invoice”. To prepare a transfer, type “Send EUR 10 to” followed by the verified IBAN. You will review the details before confirming."
REVIEW = "No money has moved. Check the details, then reply Confirm or Cancel."
INSPECTION = (
    "Invoice check only. No payment was prepared. Verify the supplier independently before paying."
)

# Static text only. Never translate customer input, amounts, names or bank responses.
_COPY = {
    "fr": {
        CLIENT_HELP: "Essayez « Quel est mon solde ? » ou « Vérifier ma dernière facture ». Pour un virement, saisissez « Envoyer 10 EUR à » suivi de l’IBAN vérifié, puis vérifiez les détails avant de confirmer.",
        "signup": "Pour ouvrir un compte, choisissez Sign up sur la page d’accueil. Indiquez un identifiant, un mot de passe, votre nom complet, votre adresse, votre téléphone et un IBAN de référence. Le solde initial est de 0 EUR.",
        "limits": "Le plafond habituel sur cinq minutes est de 200 EUR pour un compte standard et de 2 000 EUR pour un compte premium. Votre plafond personnalisé et votre solde disponible s’appliquent.",
        "services": "Raksha propose la consultation du solde et des transactions, les virements, les paiements programmés et la gestion du profil et des documents.",
        "scheduled": "Dans Scheduled payments, saisissez l’IBAN vérifié et le montant, puis choisissez la fréquence et la première échéance.",
        "scam": "Ne faites aucun virement. Contactez votre banque via un numéro connu et ne donnez jamais accès à votre appareil.",
        "invoice_fraud": "Vérifiez le nouvel IBAN auprès de votre fournisseur en utilisant un numéro que vous connaissez déjà.",
        "credentials": "Ne communiquez jamais vos codes ni votre mot de passe. En cas de divulgation, changez-le et contactez la banque.",
        "activity": "Vérifiez vos transactions et contactez la banque par un canal fiable si vous ne reconnaissez pas un paiement.",
        "other": "Je peux expliquer comment ouvrir un compte ou les plafonds de virement. Connectez-vous pour consulter votre solde ou vérifier une facture.",
        LOGIN: "Connectez-vous pour accéder à votre compte. Pour ouvrir un compte, choisissez Sign up.",
        BALANCE: "Votre solde disponible",
        REVIEW: "Aucun virement effectué. Vérifiez les détails, puis choisissez Confirm ou Cancel.",
        INSPECTION: "Vérification de la facture uniquement. Aucun paiement préparé. Vérifiez le fournisseur avant de payer.",
    },
    "zh": {
        CLIENT_HELP: "可以问“我的余额是多少？”或“核对最新发票”。也可输入“转账10 EUR给 ”并加上已核实的 IBAN。请先核对详情，再确认转账。",
        "signup": "在首页选择 Sign up 注册。填写用户名、密码、姓名、地址、电话和参考 IBAN。标准账户的初始余额为 0 欧元。",
        "limits": "每五分钟的转账限额通常为标准账户 200 欧元、高级账户 2000 欧元。实际限额还取决于个人设置和可用余额。",
        "services": "您可以查询余额和交易记录、转账、安排定期付款、管理个人资料和上传单据。",
        "scheduled": "打开 Scheduled payments，填写已核实的收款人 IBAN 和金额，选择周期并确认首次付款日期。",
        "scam": "请暂停转账，通过已知号码联系银行。不要让陌生人远程控制设备。",
        "invoice_fraud": "请使用之前确认过的电话联系供应商，独立核实新的收款 IBAN。",
        "credentials": "请勿分享密码或验证码。如果已泄露，请立即更改密码并联系银行。",
        "activity": "请核对交易记录。如有不认识的交易，请通过可信渠道立即联系银行。",
        "other": "我可以介绍开户流程和转账限额。登录后可以查询余额、核对发票和准备转账。",
        LOGIN: "请先登录以查看账户信息。如需开户，请选择 Sign up。",
        BALANCE: "您的可用余额",
        REVIEW: "尚未转账。请核对详情，然后选择 Confirm 确认或 Cancel 取消。",
        INSPECTION: "仅核对发票，未准备付款。付款前请独立核实供应商信息。",
    },
}
_TOPICS = {value: key for key, value in PUBLIC_ANSWERS.items()}


def local_text(text: str, language: str) -> str:
    """Preserve any warning that has no reviewed translation."""
    copy = _COPY.get(language, {})
    return "\n\n".join(copy.get(_TOPICS.get(p, p), p) for p in text.split("\n\n"))


def language_for(text: str) -> str:
    """Pick a reviewed translation when the request language is recognized."""
    if re.search(r"[\u3400-\u9fff]", text):
        return "zh"
    if re.search(
        r"\b(bonjour|salut|comment|ouvrir|ouvre|créer|compte|inscrire|inscription|solde|"
        r"virement|plafonds?|facture|fournisseur|arnaque|quels?|quelles?|proposez|"
        r"paiements?|envoie|envoyer|envoyez|virer?|virez|payer?|paie|vérifie[rz]?|banque)\b",
        text,
    ):
        return "fr"
    return "en"


def quick_answer(message: str) -> dict[str, str] | None:
    """Answer public FAQs without consuming model budget. Avoid matching payment commands."""
    text = " ".join(message.casefold().split())
    if re.search(r"\b(?:send|pay|transfer to|balance|invoice|solde|facture)\b|余额|发票", text):
        return None
    if re.search(r"\b(?:scam|fraud|suspicious|password|otp|hack|arnaque)\b|诈骗|密码", text):
        return None
    if re.search(
        r"\b(?:sign[ -]?up|register|registration|inscri\w*|ouvrir|créer)\b|\b(?:open|create|start|get)\b.{0,30}\baccount\b|开户|开设.{0,5}账户|注册",
        text,
    ):
        topic = "signup"
    elif re.search(r"\b(?:limits?|plafonds?|limites?|maximum transfer)\b|限额|转账上限", text):
        topic = "limits"
    elif re.search(
        r"\b(?:services?|offers?|what can you do|proposez|offre|fonctionnalités)\b|服务|功能", text
    ):
        topic = "services"
    elif re.search(
        r"\b(?:scheduled payments?|recurring payments?|paiements? programmés?)\b|定期付款", text
    ):
        topic = "scheduled"
    else:
        return None
    return {"action": "general", "topic": topic, "language": language_for(text)}


def offline_intent(message: str, *, payments: bool) -> dict[str, str]:
    """Only whole, explicit payment requests may proceed to the normal draft checks."""
    original = " ".join(message.strip().rstrip(".!。！").split())
    text = unicodedata.normalize("NFKC", original).casefold()
    language = language_for(text)
    result = {"action": "general", "language": language, "topic": "other"}
    if re.search(
        r"(?:changed|new|updated|different|modifié|nouvel).{0,30}(?:bank|iban|account|payment)|更改.{0,8}(?:账号|账户|收款)",
        text,
    ):
        result["topic"] = "invoice_fraud"
    elif re.search(
        r"\b(?:fraud\w*|scams?|phishing|suspicious|arnaque|hameçonnage)\b|诈骗|钓鱼", text
    ):
        result["topic"] = "scam"
    elif re.search(
        r"\b(?:password|passcode|otp|pin|verification code|mot de passe)\b|密码|验证码", text
    ):
        result["topic"] = "credentials"
    elif re.search(
        r"unrecogni[sz]ed|don['’]t recogni[sz]e|didn['’]t make|unauthori[sz]ed|inconnu|未授权", text
    ):
        result["topic"] = "activity"
    elif re.search(
        r"\b(?:balance|solde|how much (?:money )?do i have|available funds)\b|余额", text
    ):
        result["action"] = "balance"
    elif re.fullmatch(
        r"(?:please )?(?:check|review|verify|inspect) (?:my |the )?(?:latest |last )?(?:invoice|bill)|vérifie[rz]? (?:ma |la )?(?:dernière )?facture|(?:查看|检查|核对)(?:我的)?(?:最新)?发票",
        text,
    ):
        result["action"] = "check_invoice"
    elif payments:
        original = re.sub(
            r"^(?:(?:please|urgently|immediately) )?(?:i (?:want|would like) to )?",
            "",
            original,
            flags=re.I,
        )
        request = re.fullmatch(
            r"(?:please )?pay (?:(?:the|my) )?(?:(?:latest|last|uploaded) )?(?:invoice|bill)"
            r"(?: i (?:just )?uploaded| (?:of|for) (?P<name>.{1,200}))?",
            original,
            re.I,
        )
        if not request:
            request = re.fullmatch(
                r"pay (?P<name>.{1,200})['’]s (?:latest |last )?(?:invoice|bill)",
                original,
                re.I,
            )
        if request:
            result["action"] = "invoice"
            if request["name"]:
                result["target_name"] = request["name"]
        elif re.fullmatch(
            r"(?:paie|payer|payez|régler) (?:la |ma )?(?:dernière )?facture|支付(?:我的)?(?:最新)?发票"
            r"|(?:paga|pagar) (?:la |mi |a )?(?:última |ultima )?(?:factura|fatura|fattura)"
            r"|(?:bezahle|bezahlen) (?:die |meine )?(?:letzte )?rechnung",
            text,
        ):
            result["action"] = "invoice"
        else:
            # Remove only a real IBAN from the syntax check. Never accept user placeholders.
            ibans = IBAN_PATTERN.findall(original)
            if len(ibans) == 1:
                command = IBAN_PATTERN.sub("<iban>", original).casefold()
                amount = r"(?:(?:eur|€) ?)?[0-9]+(?:[.,][0-9]{1,2})?(?: ?(?:eur|euros?|€))?"
                if re.fullmatch(
                    rf"(?:please )?(?:send|transfer|pay|wire|envoie|envoyer|envoyez|virer?|virez|envía|envia|envie|invia|überweise) "
                    rf"(?:{amount} (?:to|à|vers|a|para|an) (?:iban )?<iban>|(?:to|à|vers|a|para|an) (?:iban )?<iban> {amount})"
                    rf"|(?:转账|转) ?{amount} ?(?:给|到) ?<iban>",
                    command,
                ):
                    result["action"] = "transfer"
    return result
