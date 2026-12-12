import base64
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest
from test_bank import IBAN, bank, login  # noqa: F401

from raksha import pdf
from raksha.domain import invoice_fields
from raksha.security import BankError

URL = "/api/documents/pdf-preview"


def fixture(name):
    return base64.b64encode((Path(__file__).parent / "fixtures" / name).read_bytes()).decode()


@pytest.mark.parametrize("name", ["digital.pdf", "scan.pdf"])
def test_invoice_preview(bank, name):  # noqa: F811
    client, _, ledger = bank
    result = client.post(URL, headers=login(client), json={"encoded": fixture(name)})
    assert result.status_code == 200
    assert invoice_fields(result.json()["content"]) == (IBAN, "12.30")
    assert not ledger.booked
    assert all(method == "GET" for method, _, _ in ledger.requests)


def test_preview_permissions(bank):  # noqa: F811
    client, _, _ = bank
    body = {"encoded": fixture("digital.pdf")}
    with patch.object(pdf, "preview") as read:
        assert (
            client.post(URL, headers={"Origin": "http://localhost:5173"}, json=body).status_code
            == 401
        )
        headers = login(client)
        assert (
            client.post(URL, headers={**headers, "X-CSRF-Token": "wrong"}, json=body).status_code
            == 403
        )
        assert client.post(URL, headers=headers, json={**body, "target_id": "b"}).status_code == 403
        assert client.post(URL, headers=login(client, "admin"), json=body).status_code == 403
        read.assert_not_called()


@pytest.mark.parametrize("raw", [b"not a PDF", b"%PDF-broken", b"%PDF-" + b"A" * 2097152])
def test_invalid_pdf(raw):
    with pytest.raises(BankError, match="pdf_invalid"):
        pdf.preview(base64.b64encode(raw).decode())


def test_limits_and_cleanup():
    encoded = fixture("digital.pdf")
    with pdf._SLOT, pytest.raises(BankError, match="pdf_busy"):
        pdf.preview(encoded)
    with patch.object(
        subprocess, "run", side_effect=subprocess.TimeoutExpired("pdfinfo", 12)
    ) as run:
        with pytest.raises(BankError, match="pdf_invalid"):
            pdf.preview(encoded)
        assert not run.call_args.kwargs["cwd"].exists()
        assert "OPENROUTER_API_KEY" not in run.call_args.kwargs["env"]
    assert "12.30" in pdf.preview(encoded)


def test_page_limit_and_encryption():
    for info in (b"Pages: 4\nEncrypted: no", b"Pages: 1\nEncrypted: yes"):
        with patch.object(
            subprocess, "run", side_effect=lambda *a, data=info, **kw: kw["stdout"].write(data)
        ) as run:
            with pytest.raises(BankError, match="pdf_invalid"):
                pdf.preview(fixture("digital.pdf"))
            run.assert_called_once()
