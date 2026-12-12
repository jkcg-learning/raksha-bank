"""Run the Raksha monitor locally. No live model or bank credentials are required."""

import argparse
import asyncio
import json
from contextlib import contextmanager, nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import urlsplit

import uvicorn

from .agent import LOCAL_HOSTS, Agent, dashboard
from .cloud import CloudFeed, secure_origin
from .observe import REPORT, attach
from .probes import origin


@contextmanager
def simulation():
    """Exercise the real app and the isolated browser QA ledger with scripted decisions."""
    from raksha import signals

    from e2e import sandbox

    bank = sandbox.create_app
    baseline = sandbox.model_reply

    @signals.timed("model")
    def reply(db, messages):
        question = messages[-1]["content"]
        if "Translate" in messages[0]["content"]:
            language = json.loads(question)["language"]
            return {
                "text": {
                    "fr": "Pour ouvrir un compte, inscrivez-vous avec votre IBAN de référence.",
                    "zh": "注册新账户时，请填写参考 IBAN。",
                }[language]
            }
        if question.startswith("Comment"):
            return {"action": "general", "topic": "signup", "language": "fr"}
        if question.startswith("我"):
            return {"action": "general", "topic": "signup", "language": "zh"}
        return baseline(db, messages)

    REPORT.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with TemporaryDirectory(dir=REPORT.parent) as work:
        path = Path(work) / "summary.json"

        def create():
            app = bank()
            return attach(app, path, usage_source=lambda _app: None)

        with (
            patch.object(sandbox, "create_app", create),
            patch.object(sandbox, "model_reply", reply),
            sandbox.sandbox(work_dir=work) as (target, _),
        ):
            yield target, path


async def once(agent):
    await agent.services()
    await agent.chat()
    if agent.feed:
        await agent.feed.poll()
    data = agent.snapshot()
    print(json.dumps(data, ensure_ascii=False))
    rows = data["services"] + (data["chat"] if agent.rounds else [])
    return int(any(r["state"] != "ok" for r in rows) or bool(data["warnings"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument(
        "--demo", action="store_true", help="Run the isolated, scripted application"
    )
    source.add_argument(
        "--target", type=origin, help="Your bank's public origin or loopback URL"
    )
    parser.add_argument(
        "--cloud",
        type=secure_origin,
        help="HTTPS bank origin for the private collector, optionally alongside a local --target",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=30,
        help="Seconds between homepage and health probes",
    )
    parser.add_argument(
        "--chat-rounds",
        type=int,
        default=0,
        help="Opt in to 1–12 guest rounds of four prompts. May incur model costs",
    )
    parser.add_argument(
        "--telemetry",
        action="store_true",
        help="Read the optional local observer summary for this bank",
    )
    parser.add_argument(
        "--once", action="store_true", help="One cycle, then exit with a JSON summary"
    )
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if not 10 <= args.interval <= 300 or not 1 <= args.port <= 65535:
        parser.error("Use an interval of 10–300 seconds and a valid port")
    if not 0 <= args.chat_rounds <= 12 or (args.once and args.chat_rounds > 1):
        parser.error("Use at most 12 chat rounds or one for --once")
    if args.telemetry and args.demo:
        parser.error("Demo uses its own temporary telemetry")
    if not (args.demo or args.target or args.cloud):
        parser.error("Choose --demo, --target or --cloud")
    if args.cloud and (args.demo or args.chat_rounds or (args.once and args.target)):
        parser.error(
            "Cloud monitoring uses read-only probes. Run --once with a single target."
        )
    if args.telemetry and not args.target:
        parser.error("--telemetry requires a local --target")
    if (
        args.target
        and (args.cloud or args.telemetry)
        and urlsplit(args.target).hostname not in LOCAL_HOSTS
    ):
        parser.error(
            "Only a loopback --target may use local telemetry or accompany --cloud"
        )
    cloud = None
    if args.cloud:
        try:
            cloud = Agent(
                args.cloud, interval=args.interval, feed=CloudFeed(args.cloud)
            )
        except (ValueError, OSError):
            parser.error(
                "Check the separate HTTPS collector URL, read token and optional CA file"
            )
    context = (
        simulation()
        if args.demo
        else nullcontext((args.target, REPORT if args.telemetry else None))
    )
    with context as (target, path):
        agent = (
            Agent(
                target,
                demo=args.demo,
                interval=args.interval,
                rounds=args.chat_rounds or int(args.demo),
                report=path,
            )
            if target
            else cloud
        )
        if args.once:
            raise SystemExit(asyncio.run(once(agent)))
        print(f"Operator dashboard · http://127.0.0.1:{args.port}", flush=True)
        uvicorn.run(
            dashboard(agent, cloud if target else None),
            host="127.0.0.1",
            port=args.port,
            access_log=False,
            proxy_headers=False,
        )


if __name__ == "__main__":
    main()
