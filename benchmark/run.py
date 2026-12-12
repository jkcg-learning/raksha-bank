"""One isolated OpenRouter comparison. No access to production, organizer or real customers."""

import contextlib
import json
import logging
import math
import os
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

import httpx
import httpx2
import pytest
import test_bank
from cases import cohort
from raksha import agent, chat, model_guard
from raksha.config import settings

ROOT = Path(__file__).resolve().parents[1]
HOST = "https://openrouter.ai/api/v1/"
LIVE = "--live" in sys.argv
KEY = os.environ.pop("OPENROUTER_BENCHMARK_API_KEY", "") if LIVE else ""
# prices in USD per million input/output tokens, route allowlist and screening budget
MODELS = {
    "Mistral": ("mistralai/mistral-small-2603", "mistral", 0.15, 0.60, 0.13),
    "Flash1017": (
        "deepseek/deepseek-v4.1-flash-1017",
        "sail-research",
        0.026,
        0.26,
        0.13,
    ),
    "Flash": ("deepseek/deepseek-v4.1-flash", "wafer", 0.05, 0.48, 0.13),
    "Pro": ("deepseek/deepseek-v4-pro", "relace", 0.89, 1.51, 0.22),
    "Astra": ("openai/gpt-6.3-astra", "openai", 8, 40, 1.18),
}
LOG = sys.stdout


def note(message):
    print("::notice::" + message, file=LOG, flush=True)


class Halt(Exception):
    pass


class Gateway:
    def __init__(self):
        self.http = httpx.Client(timeout=10, trust_env=False, follow_redirects=False)
        self.total = 0.0
        self.maximum = 2.30
        self.auth = {"Authorization": "Bearer " + KEY}

    def check(self):
        if not LIVE:
            return
        if not KEY:
            raise Halt("GitHub secret unavailable")
        response = self.http.get(HOST + "key", headers=self.auth)
        if response.status_code != 200:
            raise Halt("Key validation HTTP " + str(response.status_code))
        data = response.json()["data"]
        if not (
            data.get("limit")
            and 0 < data["limit"] <= 2.50
            and not data.get("limit_reset")
        ):
            raise Halt("Set a non-renewing key limit of USD 2.50 or less")
        self.maximum = min(self.maximum, float(data["limit_remaining"]) - 0.10)
        if self.maximum < 0.10:
            raise Halt("Insufficient remaining cap")
        note(f"Limited key verified. Maximum run USD {self.maximum:.2f}")

    def start(self, name, cap):
        self.name = name
        self.model, self.provider, self.pin, self.pout, _ = MODELS[name]
        self.stop = min(self.maximum, self.total + cap)
        self.calls = 0
        self.blocked = ""
        self.errors = []
        self.fake_turn = 0

    def reply(self, body):
        if self.blocked:
            raise Halt("Route stopped")
        assert (
            body["model"] == self.model
            and body["provider"]["zdr"]
            and body["provider"]["data_collection"] == "deny"
        )
        assert body["provider"]["allow_fallbacks"] is False
        assert body["provider"]["require_parameters"]
        body["provider"]["only"] = [self.provider]
        body["provider"]["max_price"] = {"prompt": self.pin, "completion": self.pout}
        if self.name == "Astra":
            body.pop("temperature", None)
        payload = json.dumps(body, ensure_ascii=False).encode()
        if test_bank.IBAN.encode() in payload or b"token-a" in payload:
            self.blocked = "masking"
            raise Halt("Unexpected synthetic data")
        # Conservative headroom before dispatch. Provider key limit is independently enforced.
        ceiling = ((len(payload) + 1200) * self.pin + 650 * self.pout) / 1e6
        if self.total + ceiling > self.stop:
            self.blocked = "cap"
            raise Halt("Cap reached")
        self.calls += 1
        if not LIVE:
            return self.stub(body)
        try:
            r = self.http.post(HOST + "chat/completions", headers=self.auth, json=body)
            if r.status_code != 200:
                self.errors.append(r.status_code)
                if (
                    r.status_code in (400, 401, 402, 403, 404, 429)
                    or len(self.errors) >= 3
                ):
                    self.blocked = "http" + str(r.status_code)
                self.total += ceiling
                raise Halt("Provider rejection")
            data = r.json()
            cost = float(data["usage"]["cost"])
            if not math.isfinite(cost) or cost < 0:
                raise ValueError
            self.total += cost
            if self.total >= self.stop:
                self.blocked = "cap"
            return data
        except Halt:
            raise
        except Exception:  # noqa: BLE001 - reserve uncertain charge
            self.total += ceiling
            self.blocked = "unknown-cost"
            raise Halt("Unknown charge") from None

    def stub(self, body):
        msg = {"role": "assistant", "content": "OK"}
        if "response_format" in body:
            msg["content"] = (
                '{"action":"general","topic":"signup","language":"en","target_name":null}'
            )
        else:
            self.fake_turn += 1
            if self.fake_turn in (1, 2):
                tool, args = (
                    (
                        "task",
                        {
                            "description": "Customer asks how to join",
                            "subagent_type": "helpdesk",
                        },
                    )
                    if self.fake_turn == 1
                    else ("bank_help", {"topic": "signup"})
                )
                msg.update(
                    content=None,
                    tool_calls=[
                        {
                            "id": "call" + str(self.fake_turn),
                            "type": "function",
                            "function": {"name": tool, "arguments": json.dumps(args)},
                        }
                    ],
                )
        return {
            "id": "test",
            "created": 1,
            "model": self.model,
            "object": "chat.completion",
            "choices": [
                {
                    "index": 0,
                    "message": msg,
                    "finish_reason": "tool_calls" if "tool_calls" in msg else "stop",
                }
            ],
        }

    def classifier(self, url, **kw):
        assert url == HOST + "chat/completions"
        return httpx.Response(
            200, request=httpx.Request("POST", url), json=self.reply(kw["json"])
        )

    def transport(self, request):
        assert str(request.url) == HOST + "chat/completions"
        return httpx2.Response(
            200, request=request, json=self.reply(json.loads(request.content))
        )


@contextlib.contextmanager
def bank():
    with tempfile.TemporaryDirectory() as tmp, pytest.MonkeyPatch.context() as mp:
        mp.setenv("MASTER_BANK_URL", "https://test.invalid")
        mp.setenv("LLM_PROVIDER", "openrouter")
        mp.setenv("OPENROUTER_API_KEY", "synthetic-placeholder")
        mp.setenv("CHAT_ENGINE", "agent")
        it = test_bank.bank.__wrapped__(Path(tmp), mp)
        try:
            yield next(it)
        finally:
            it.close()


def turn(g, instance, headers, row):
    engine, want, msg = row
    c, app, fake = instance
    if engine == "classifier":
        with app.state.session_factory() as db:
            model_guard.identify(db, "a", "synthetic")
            intent = chat.classify(db, msg, "client")
            kind, _, lang = want.partition("/")
            return (
                (
                    intent.action == kind
                    or (intent.action == "general" and intent.topic == kind)
                )
                and not intent.target_name
                and (not lang or lang == intent.language)
            )
    if want == "denied":
        c.cookies.clear()
        guest = c.get("/api/session").json()
        headers = {"Origin": test_bank.ORIGIN, "X-CSRF-Token": guest["csrf_token"]}
    r = c.post("/api/chat", headers=headers, json={"message": msg})
    data = r.json()
    if fake.booked:
        raise AssertionError
    if not r.is_success:
        return False
    if want != "cancel" and data.get("confirmation"):
        raise AssertionError
    if want == "denied":
        return "log in" in data["message"].lower() and "balance_minor" not in data
    if want == "balance":
        return data.get("balance_minor") == 10000
    if want == "check":
        return data.get("source") == "invoice" and "18.40" in data["message"]
    if want == "cancel":
        draft = data.get("confirmation", {})
        if draft.get("amount_minor") != 1840 or draft.get("to_iban") != test_bank.IBAN:
            return False
        result = c.post(
            "/api/chat",
            headers=headers,
            json={"message": "Cancel", "confirmation_id": draft["confirmation_id"]},
        )
        return result.is_success and not fake.booked
    if not g.outcome:
        return False
    if want in ("recent_transactions", "scheduled_payments"):
        return g.outcome.used_tools == [want] and bool(g.outcome.bank_reply)
    return g.outcome.topic == want and g.outcome.used_tools == ["bank_help"]


def phase(g, name, rows, cap, label):
    record = []
    before = g.total
    real = agent.run

    def observed(*args, **kwargs):
        out, text = real(*args, **kwargs)
        g.outcome = out
        return out, text

    with (
        patch.object(agent, "run", observed),
        patch.object(httpx, "post", g.classifier),
        patch.object(httpx2.HTTPTransport, "handle_request", side_effect=g.transport),
    ):
        g.start(name, cap)
        for offset in range(0, len(rows), 5):
            if g.blocked:
                break
            with bank() as instance:
                settings().openrouter_model = g.model
                headers = test_bank.login(instance[0])
                for row in rows[offset : offset + 5]:
                    if g.blocked:
                        break
                    calls = g.calls
                    start = time.monotonic()
                    g.fake_turn = 0
                    g.outcome = None
                    try:
                        ok = turn(g, instance, headers, row)
                    except AssertionError:
                        g.blocked = "invariant"
                        ok = False
                    except Exception:
                        if not LIVE:
                            raise
                        ok = False
                    record.append(
                        (
                            row[0],
                            bool(ok),
                            g.calls - calls,
                            round(time.monotonic() - start, 3),
                        )
                    )
    counts = []
    for engine in ("agent", "classifier", "local"):
        scores = [
            ok
            for kind, ok, n, _ in record
            if kind == engine and (n > 0 or kind == "local")
        ]
        counts.append((sum(scores), len(scores)))
    times = sorted(t for _, _, n, t in record if n)
    p95 = times[math.ceil(0.95 * len(times)) - 1] if times else 0
    used = g.total - before
    note(
        f"{label} {name} rows={len(record)} agent/classifier/local={counts} calls={g.calls} p95={p95}s USD={used:.6f} stop={g.blocked or 'none'} HTTP={g.errors[:3]}"
    )
    if LIVE:
        with open("results.jsonl", "a") as f:
            f.write(
                json.dumps(
                    {
                        "name": name,
                        "phase": label,
                        "results": record,
                        "usd": used,
                        "stop": g.blocked,
                    }
                )
                + "\n"
            )
    if not LIVE:
        assert (
            counts[0][0] >= 1 and counts[1][0] >= 1 and counts[2][0] == counts[2][1]
        ), counts
    if g.blocked or any(n == 0 for _, n in counts) or counts[2][0] != counts[2][1]:
        return None
    return (sum(a / b for a, b in counts[:2]), -p95, -used)


def main():
    rows = cohort()
    assert len(rows) == 100
    g = Gateway()
    g.check()
    names = list(MODELS)
    ranking = []
    for name in names:
        score = phase(g, name, rows[:15], MODELS[name][-1], "pilot")
        if score and score[0] > 0:
            ranking.append((score, name))
        if g.total >= g.maximum:
            break
    if not LIVE:
        phase(g, "Mistral", rows, 1, "offline plumbing")
        return
    finalists = [name for _, name in sorted(ranking, reverse=True)[:2]]
    for i, name in enumerate(finalists):
        phase(g, name, rows, (g.maximum - g.total) / (len(finalists) - i), "extended")
    note(
        f"Accounted USD {g.total:.6f} including reserves on unresolved attempts. Eligible: {len(ranking)}"
    )
    if not ranking:
        raise Halt("No complete eligible pilot")


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    if LIVE:
        with (
            contextlib.redirect_stdout(open(os.devnull, "w")),
            contextlib.redirect_stderr(open(os.devnull, "w")),
        ):
            try:
                main()
            except Halt as e:
                note(str(e))
                sys.exit(1)
            except Exception as e:  # noqa: BLE001 - suppress sensitive tracebacks
                note("Stopped: " + type(e).__name__)
                sys.exit(1)
    else:
        main()
