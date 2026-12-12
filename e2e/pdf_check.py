"""Check real local extraction, discard, storage and payment review on a synthetic ledger."""

import re
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from sandbox import ASK_INVOICE, sandbox

fixtures = Path(__file__).resolve().parents[1] / "backend/tests/fixtures"
with sandbox() as (url, ledger), sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(service_workers="block")
    page.set_default_timeout(12000)
    page.route(
        "**/*",
        lambda r: r.continue_() if r.request.url.startswith(url + "/") else r.abort(),
    )

    def button(name):
        return page.get_by_role("button", name=name, exact=True)

    page.goto(url)
    button("Log in").click()
    page.get_by_label("Username", exact=True).fill("client")
    page.get_by_label("Password", exact=True).fill(ledger.password)
    button("Log in").click()
    button("Documents").click()
    before = len(ledger.documents)
    page.locator('input[type="file"]').set_input_files(fixtures / "digital.pdf")
    expect(page.get_by_label("Document text")).to_have_value(re.compile("12[.]30"))
    button("Open chatbot").click()
    for action in ("Discard", "Save invoice text"):
        page.get_by_label("Invoice file", exact=True).set_input_files(
            fixtures / "scan.pdf"
        )
        expect(page.locator(".invoice-preview")).to_contain_text("12.30", timeout=12000)
        assert len(ledger.documents) == before and ledger.transfer_attempts == 0
        button(action).click()
    expect(page.get_by_role("log")).to_contain_text("Invoice text saved")
    assert len(ledger.documents) == before + 1
    page.get_by_label("Message Raksha").fill(ASK_INVOICE)
    button("Send message").click()
    expect(button("Confirm")).to_be_visible()
    expect(page.locator(".chat-review")).to_contain_text("€12.30")
    expect(page.locator(".chat-review")).to_contain_text("FR1420041010050500013M02606")
    button("Cancel").click()
    expect(button("Confirm")).to_have_count(0)
    assert ledger.transfer_attempts == 0
    browser.close()
    print(
        "PDF preview, discard, OCR, document save, payment review and cancellation passed"
    )
