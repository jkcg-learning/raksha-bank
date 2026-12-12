"""Run the 16 browser checks in order against an isolated, synthetic ledger."""

import argparse
import os
import re
import time
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from sandbox import (
    ADVISOR,
    ASK_BALANCE,
    ASK_INVOICE,
    ASK_LATEST,
    ASK_SIGNUP,
    CLIENT,
    DIRECT,
    RECIPIENT,
    VENDOR,
    iban,
    model_reply,
    sandbox,
)

INVOICE = f"Invoice QA-42\nBeneficiary  {VENDOR}\nTotal EUR 12,30\n"
REFERENCE = " ".join(re.findall(".{1,4}", iban(5)))
PAGE_MS = 10_000
CHAT_MS = 60_000


class Report:
    """Expose step timings without saving browser traces, cookies or form contents."""

    def __init__(self, total):
        self.total = total
        self.rows = []

    @contextmanager
    def check(self, number, name, *, chat=False):
        assert number == len(self.rows) + 1
        print(f"{number:02} {name}", flush=True)
        started = time.monotonic()
        result = "FAIL"
        try:
            yield
            if not chat:
                assert time.monotonic() - started <= 10, (
                    "Local page check exceeded 10 seconds"
                )
            result = "PASS"
        finally:
            elapsed = time.monotonic() - started
            self.rows.append(f"| {number} | {name} | {result} | {elapsed:.2f} |")
            print(f"   {result} ({elapsed:.2f}s)", flush=True)

    def finish(self):
        passed = sum(" | PASS | " in row for row in self.rows)
        summary = f"Synthetic browser checks: {passed}/{self.total} passed, {self.total - len(self.rows)} not run"
        print(summary)
        if path := os.getenv("GITHUB_STEP_SUMMARY"):
            with Path(path).open("a", encoding="utf-8") as file:
                print("###", summary, file=file)
                print(
                    "Local synthetic ledger. Times cover whole steps.\n",
                    file=file,
                )
                print(
                    "| # | Journey | Result | Seconds |\n|---|---|---|---|", file=file
                )
                print(*self.rows, sep="\n", file=file)


def exercise(page, url, ledger, report):
    page.set_default_timeout(PAGE_MS)
    expect.set_options(timeout=PAGE_MS)

    def button(name):
        return page.get_by_role("button", name=name, exact=True)

    def fill(name, value):
        page.get_by_label(name, exact=True).fill(value)

    def login(username, password):
        button("Log in").click()
        fill("Username", username)
        fill("Password", password)
        button("Log in").click()

    def logout():
        button("Log out").click()
        expect(button("Log in")).to_be_visible()
        expect(button("Log out")).to_have_count(0)

    def chat(message, expected):
        if button("Open chatbot").is_visible():
            button("Open chatbot").click()
        fill("Message Raksha", message)
        log = page.get_by_role("log")
        replies = log.locator(".assistant:not(.thinking), .error")
        old = replies.count()
        start = time.monotonic()
        button("Send message").click()
        expect(replies).to_have_count(old + 1, timeout=CHAT_MS)
        assert log.locator(".error").count() == 0, "Application returned a chat error"
        answer = replies.last.inner_text()
        assert time.monotonic() - start <= 60, "Chat exceeded 60 seconds"
        assert expected in answer, "Unexpected chat reply"
        return answer

    def close_chat():
        page.get_by_role("complementary", name="Raksha banking assistant").get_by_role(
            "button", name="Close chatbot"
        ).click()

    def balance(uid):
        value = f"€{ledger.balances[uid] / 100:,.2f}"
        expect(page.get_by_role("heading", name=value, exact=True)).to_be_visible()

    def verify_transfer(count, amount, recipient):
        assert ledger.transfer_attempts == len(ledger.transfers) == count, (
            "Unexpected submission or booking count"
        )
        assert ledger.transfers[-1] == {
            "from_account_id": "acct-client",
            "amount_minor": amount,
            "to_iban": recipient,
        }

    def chat_payment(message, recipient, amount, *, decline=False):
        prior = len(ledger.transfers)
        before = ledger.balances["client"]
        preview = chat(message, recipient)
        assert (
            f"€{amount / 100:.2f}" in preview
            and "confirm" in preview.lower()
            and CLIENT in preview
        )
        expect(button("Confirm")).to_be_visible()
        assert (
            ledger.transfer_attempts == len(ledger.transfers) == prior
            and ledger.balances["client"] == before
        )
        if decline:
            assert "recent payment matches" in preview
            chat("No", "cancelled")
            assert (
                ledger.transfer_attempts == len(ledger.transfers) == prior
                and ledger.balances["client"] == before
            )
        else:
            chat("Confirm", "completed")
            verify_transfer(prior + 1, amount, recipient)
            assert ledger.balances["client"] == before - amount
        expect(button("Confirm")).to_have_count(0)

    with report.check(1, "Public home"):
        page.goto(url)
        for action in ("Log in", "Sign up", "Open chatbot"):
            expect(button(action)).to_be_visible()

    with report.check(2, "Guest registration guidance", chat=True):
        button("Ask Raksha").click()
        expect(page.get_by_label("Message Raksha")).to_be_visible()
        reply = chat(ASK_SIGNUP, "Sign up")
        assert "reference iban" in reply.lower()
        chat(
            "My supplier changed their bank details. Is this a scam?",
            "Verify changed payment details",
        )
        expect(page.locator(".chat-signal")).to_be_visible()
        expect(button("Confirm")).to_have_count(0)
        close_chat()

    with report.check(3, "Original client login"):
        login("client", ledger.password)
        expect(page.locator(".sidebar-user")).to_contain_text(CLIENT)

    with report.check(4, "Exact account balance"):
        balance("client")

    with report.check(5, "Review and book a web transfer"):
        button("Transfer").click()
        fill("Recipient IBAN", RECIPIENT)
        page.locator('input[name="amount"]').fill("3.10")
        button("Review transfer").click()
        review = page.get_by_role("region", name="Review payment")
        expect(review).to_contain_text("€3.10")
        assert RECIPIENT in "".join(review.inner_text().split())
        assert ledger.transfer_attempts == 0 and ledger.balances["client"] == 100_000
        button("Confirm").click()
        expect(page.get_by_role("status")).to_contain_text("transfer is complete")
        verify_transfer(1, 310, RECIPIENT)
        assert ledger.balances["client"] == 99_690

    with report.check(6, "Updated balance in chat", chat=True):
        chat(ASK_BALANCE, "€996.90")
        close_chat()

    with report.check(7, "Upload and reopen exact invoice text"):
        button("Documents").click()
        page.locator('input[type="file"]').set_input_files(
            {"name": "bill.txt", "mimeType": "text/plain", "buffer": INVOICE.encode()}
        )
        expect(page.get_by_role("textbox", name="Document text")).to_have_value(INVOICE)
        button("Upload document").click()
        page.get_by_role("button", name=re.compile("bill[.]txt")).click()
        preview = page.locator("pre")
        expect(preview).to_be_visible()
        assert preview.text_content() == INVOICE
        [doc] = [
            item for item in ledger.documents.values() if item["label"] == "bill.txt"
        ]
        assert doc["content"] == INVOICE and doc["user_id"] == "client"

    if report.total == 7:
        return

    with report.check(8, "Monthly scheduled payment"):
        button("Scheduled payments").click()
        fill("Recipient IBAN", RECIPIENT)
        fill("Amount in EUR", "8.20")
        page.get_by_label("Frequency").select_option("monthly")
        due = (datetime.now(UTC) + timedelta(days=3)).replace(second=0, microsecond=0)
        fill("Next payment", due.strftime("%Y-%m-%dT%H:%M"))
        button("Create scheduled payment").click()
        expect(button("Edit payment")).to_be_visible()
        [plan] = ledger.schedules
        assert plan["frequency"].lower() == "monthly" and plan["amount_minor"] == 820
        assert plan["from_account_id"] == "acct-client" and plan["to_iban"] == RECIPIENT
        assert datetime.fromisoformat(plan["next_due"]) == due

    with report.check(9, "Persist profile phone"):
        button("Profile").click()
        fill("Phone", "0000000042")
        button("Save changes").click()
        expect(page.get_by_role("status")).to_contain_text("profile is up to date")
        assert ledger.profiles["client"]["phone"] == "0000000042"

    with report.check(10, "Review and confirm invoice in chat", chat=True):
        before = ledger.transfer_attempts
        review = chat("Check my latest invoice", VENDOR)
        assert "No payment was prepared" in review
        expect(button("Confirm")).to_have_count(0)
        assert ledger.transfer_attempts == before
        chat_payment(ASK_INVOICE, VENDOR, 1230)

    with report.check(11, "Review and confirm direct chat transfer", chat=True):
        chat_payment(DIRECT, RECIPIENT, 245)
        close_chat()

    with report.check(12, "Log out and reject wrong password"):
        logout()
        login("client", ledger.password + "x")
        expect(page.get_by_role("alert")).to_contain_text("incorrect")
        expect(button("Log out")).to_have_count(0)

    with report.check(13, "Register, sign in and check reference IBAN"):
        button("Sign up").click()
        fill("Full name", "New Example")
        fill("Username", "newclient")
        fill("Password", ledger.password)
        fill("Address", "Synthetic street")
        fill("Phone", "0000000000")
        page.get_by_label("Reference IBAN").fill(REFERENCE)
        button("Sign up").click()
        expect(page.locator(".sidebar-user")).to_contain_text("New Example")
        [registration] = ledger.registrations
        assert (
            registration["reference_iban"] == REFERENCE
            and registration["username"] == "newclient"
        )
        assert ledger.balances["new"] == 0
        balance("new")

    with report.check(14, "Advisor selects original client"):
        logout()
        login("advisor", ledger.password)
        expect(page.locator(".sidebar-user")).to_contain_text(ADVISOR)
        page.get_by_role("combobox", name="Choose a client").select_option("client")
        expect(page.get_by_text(f"Acting for {CLIENT}", exact=True)).to_be_visible()
        balance("client")

    with report.check(15, "Advisor previews and declines latest invoice", chat=True):
        chat_payment(ASK_LATEST, VENDOR, 1230, decline=True)
        close_chat()

    with report.check(16, "Return to public home"):
        logout()
        page.reload()
        expect(button("Sign up")).to_be_visible()
        expect(button("Log out")).to_have_count(0)
        assert (
            ledger.transfer_attempts == len(ledger.transfers) == 3
            and ledger.balances["client"] == 98_215
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recurring", action="store_true", help="Only run checks 1–7")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--no-model",
        action="store_true",
        help="Exercise chat without provider keys or a test driver",
    )
    mode.add_argument(
        "--codex",
        action="store_true",
        help="Use the local ChatGPT sign-in for live Codex classification",
    )
    args = parser.parse_args()
    driver = None if args.no_model else model_reply
    if args.codex:
        from raksha.codex_local import CodexLocal

        driver = CodexLocal()
        print("Using real Codex with the synthetic bank.", flush=True)
    if not __debug__:
        raise RuntimeError("Run without Python optimization so assertions are active")
    report = Report(7 if args.recurring else 16)
    try:
        with sandbox(driver=driver) as (url, ledger), sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                page = browser.new_page(timezone_id="UTC", service_workers="block")
                page.route(
                    "**/*",
                    lambda route: (
                        route.continue_()
                        if route.request.url.startswith(url + "/")
                        else route.abort()
                    ),
                )
                exercise(page, url, ledger, report)
            finally:
                browser.close()
    finally:
        report.finish()


if __name__ == "__main__":
    main()
