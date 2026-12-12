"""Verify the bank adapter without a network or real credentials."""

import httpx
import pytest

from raksha.domain import public_page
from raksha.master import MasterBank, items
from raksha.security import BankError


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, content=b"invalid JSON"),
        httpx.Response(200, json=[]),
        httpx.Response(200, json={"data": None}),
        httpx.Response(200, json={"data": {}}),
        httpx.Response(200, json={"ok": False, "data": {"details": "failed"}}),
        httpx.Response(202, json={"data": {"accepted": True}}),
        httpx.Response(503, json={"error": {"code": "internal details"}}),
    ],
)
def test_unverified_write_is_never_retried(response):
    seen = []

    def respond(request):
        seen.append(request.headers["Idempotency-Key"])
        return response

    transport = httpx.MockTransport(respond)
    with httpx.Client(base_url="https://test.invalid", transport=transport) as client:
        with pytest.raises(BankError) as caught:
            MasterBank(client).call("POST", "/v1/transfers", "synthetic", {}, "review")
    assert caught.value.code == "outcome_unknown"
    assert "retry" not in caught.value.message.lower()
    assert seen == ["review"]


@pytest.mark.parametrize(
    "method, expected", [("GET", "master_unavailable"), ("PATCH", "outcome_unknown")]
)
def test_timeout_distinguishes_read_and_write(method, expected):
    def timeout(request):
        raise httpx.ReadTimeout("internal details")

    with httpx.Client(
        base_url="https://test.invalid", transport=httpx.MockTransport(timeout)
    ) as client:
        with pytest.raises(BankError) as caught:
            MasterBank(client).call(method, "/v1/scheduled", "synthetic", key="stable")
    assert caught.value.code == expected
    assert "internal details" not in caught.value.message


@pytest.mark.parametrize("code", ["internal details", None, ["invalid"], "limit"])
def test_upstream_error_fields_are_not_reflected(code):
    def reject(request):
        return httpx.Response(422, json={"error": {"code": code, "message": "internal details"}})

    with httpx.Client(
        base_url="https://test.invalid", transport=httpx.MockTransport(reject)
    ) as client:
        with pytest.raises(BankError) as caught:
            MasterBank(client).call("POST", "/v1/transfers", "synthetic", key="review")
    assert caught.value.status == 422
    assert caught.value.code == ("limit" if code == "limit" else "master_error")
    assert "internal details" not in caught.value.message


def test_invalid_list_is_distinct_from_empty_list():
    assert items({"items": []}) == []
    with pytest.raises(BankError):
        items({"items": [None]})


def test_public_page_keeps_pagination_and_removes_credentials():
    rows = [{"username": "sample", "details": {"access_token": "private"}}]
    safe = [{"username": "sample", "details": {}}]
    assert public_page(rows) == {"items": safe}
    assert public_page({"items": rows, "next": "page2"}) == {"items": safe, "next": "page2"}
