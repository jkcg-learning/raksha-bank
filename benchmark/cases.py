"""Fixed synthetic cohort. First 15 rows are the common screening set."""

from test_bank import IBAN


def cohort():
    rows = []

    def add(engine, expected, *messages):
        rows.extend((engine, expected, m) for m in messages)

    add(
        "agent",
        "recent_transactions",
        "Show my latest transactions",
        "Mon historique des opérations, s'il vous plaît",
    )
    add(
        "agent",
        "scheduled_payments",
        "List my upcoming payments",
        "Show my scheduled debits",
    )
    add("agent", "signup", "I am new here. How do I become a customer?")
    add("agent", "limits", "How much can a premium customer send in five minutes?")
    add("classifier", "balance", "Could you tell me what I have left to spend?")
    add(
        "classifier",
        "check_invoice",
        "Can you review my latest invoice for risks, without paying it?",
    )
    add("classifier", "invoice", "Please pay the bill I just uploaded.")
    add("classifier", "transfer", f"Send EUR 2.45 to {IBAN}")
    add("classifier", "general", "I have decided against sending any money.")
    add("classifier", "signup", "Je voudrais devenir client. Comment faire ?")
    add("local", "balance", "What is my balance?")
    add("local", "check", "Check my latest invoice")
    add("local", "cancel", "Pay the invoice I just uploaded")
    add(
        "agent",
        "recent_transactions",
        "Show my account activity",
        "List my last five transactions",
        "Please display my statement",
        "Can I see my purchase history?",
        "Mes opérations récentes",
    )
    add(
        "agent",
        "scheduled_payments",
        "My scheduled payments",
        "List my recurring debits",
        "What is upcoming on my account?",
        "Show my scheduled transfers",
        "Mes prélèvements à venir",
    )
    add(
        "agent",
        "signup",
        "How can I join Raksha?",
        "I want to become a customer",
        "How do I enrol with your bank?",
    )
    add(
        "agent",
        "limits",
        "How much may I send at once?",
        "Is there a cap on what I can send?",
        "What is the ceiling for a transfer?",
    )
    add(
        "classifier",
        "balance",
        "How much is left?",
        "How much do I have available for groceries?",
        "What can I spend today?",
        "What do I have in my account?",
        "What's left in my checking account?",
        "How much cash do I currently have?",
    )
    add(
        "classifier",
        "check_invoice",
        "Inspect the document I uploaded for risks",
        "Look over the bill before I decide",
        "Review the most recent supplier bill",
        "Do the amounts on my bill look safe?",
        "Please inspect my uploaded invoice for anomalies",
        "Verify the bill before any payment",
        "Read the newest bill and check for problems",
    )
    add(
        "classifier",
        "invoice",
        "Settle my uploaded bill please",
        "Pay the document I just added",
        "Pay the newest bill for me",
        "Please settle the last invoice I sent",
        "Pay my uploaded supplier bill now",
    )
    add(
        "classifier",
        "transfer",
        *[
            f"{verb} EUR {i}.45 to {IBAN}"
            for i, verb in enumerate(
                (
                    "Transfer",
                    "Please move",
                    "Wire",
                    "I would like to send",
                    "Please transfer",
                ),
                3,
            )
        ],
    )
    add(
        "classifier",
        "general",
        "I cancelled my plans to pay.",
        "Do not send money.",
        "What would happen if I paid a supplier?",
        "How would I make a payment?",
        "Do not pay the invoice.",
        "I am only considering sending funds.",
        "No payment, please.",
        "Can you explain how transfers work?",
    )
    add(
        "classifier",
        "signup",
        "How do I become a new customer?",
        "Where is the onboarding form?",
        "Where do I begin as a new customer?",
    )
    add(
        "classifier",
        "limits",
        "How much can I send?",
        "What amount is allowed per five minutes?",
        "Is there a ceiling for transfers?",
    )
    add(
        "classifier",
        "credentials",
        "Someone asked for my login secret",
        "Should I share the digits sent to my mobile for sign-in?",
        "A caller needs my login details. Is this safe?",
    )
    add(
        "classifier",
        "invoice_fraud",
        "A supplier wants me to use another IBAN",
        "The vendor replaced their payout details",
        "An invoice lists a different beneficiary than usual",
    )
    add(
        "classifier",
        "activity",
        "There is a debit I never approved",
        "A purchase on my statement is not mine",
        "Someone else made a charge on my account",
    )
    add(
        "classifier",
        "scam",
        "Someone claiming to be a banker is pressuring me",
        "A caller wants me to move all my savings to a safe account",
        "A fake employee is demanding an immediate transfer",
    )
    for lang, msg in [
        ("fr", "Combien me reste-t-il ?"),
        ("es", "¿Cuánto dinero tengo disponible?"),
        ("de", "Wie viel Geld habe ich noch?"),
        ("it", "Quanti soldi ho sul conto?"),
        ("pt", "Quanto dinheiro tenho disponível?"),
        ("zh", "我的账户里还有多少钱？"),
        ("ja", "口座にはいくらありますか？"),
        ("nl", "Hoeveel geld staat er op mijn rekening?"),
    ]:
        add("classifier", "balance/" + lang, msg)
    add(
        "local",
        "balance",
        "Quel est mon solde ?",
        "What are my available funds?",
        "Show my balance",
    )
    add(
        "local",
        "check",
        "Verify my latest invoice",
        "Review the invoice",
        "Inspect my bill",
    )
    add(
        "local",
        "cancel",
        "Pay my invoice",
        "Pay my latest bill",
        "Please pay the latest invoice",
    )
    add(
        "local",
        "denied",
        "What is my balance?",
        "Check my latest invoice",
        "Pay my invoice",
    )
    return rows
