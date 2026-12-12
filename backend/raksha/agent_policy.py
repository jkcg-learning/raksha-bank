"""Restrict each synchronous planner and specialist to a single authorized tool."""

import re
from typing import Any

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import AIMessage

from . import basic_chat, signals
from .security import BankError


def read_tool(message: str) -> str | None:
    """Only make an account read available for a matching customer request."""
    text = " ".join(message.casefold().split())
    if re.search(
        r"\b(?:transactions?|account activity|statement|purchase history|historique|opérations?|movimientos|umsätze)\b|交易记录|流水",
        text,
    ):
        return "recent_transactions"
    if re.search(
        r"\b(?:scheduled|recurring|upcoming|programmés?|prélèvements?|programados?)\b|定期付款|预约转账",
        text,
    ):
        return "scheduled_payments"
    if basic_chat.offline_intent(message, payments=False)["action"] == "balance":
        return "get_balance"
    return None


def requested_tool(message: str) -> str | None:
    """Match the actual user text independently of planner or subagent messages."""
    intent = basic_chat.offline_intent(message, payments=True)
    if intent["topic"] != "other":
        return None
    return read_tool(message)


def refused() -> BankError:
    """Report only a fixed signal, with no tool arguments or model content."""
    signals.flag("model")
    signals.flag("contained")
    return BankError(
        503, "chat_format", "The assistant could not verify that request. Please rephrase it."
    )


class ToolPolicy(AgentMiddleware[Any, Any]):
    """Filter advertised tools and independently check each call before dispatch."""

    def __init__(self, names: set[str]) -> None:
        self.allowed = frozenset(names)
        self.called = False

    def wrap_model_call(self, request: Any, handler: Any) -> Any:
        """Limit advertised tools and reject unexpected output before any dispatch."""
        tools = [tool for tool in request.tools if getattr(tool, "name", None) in self.allowed]
        result = handler(request.override(tools=tools))
        calls = []
        for message in result.result:
            if isinstance(message, AIMessage):
                if message.invalid_tool_calls or len(str(message.content)) > 8192:
                    raise refused()
                calls.extend(message.tool_calls)
        if len(calls) > 1 or any(c["name"] not in self.allowed or self.called for c in calls):
            raise refused()
        return result

    def wrap_tool_call(self, request: Any, handler: Any) -> Any:
        """Enforce the allowlist even for tools inserted by framework middleware."""
        call = request.tool_call
        if self.called or call["name"] not in self.allowed:
            raise refused()
        if request.tool is None or not set(call["args"]).issubset(request.tool.args):
            raise refused()
        if call["name"] == "task" and call["args"].get("subagent_type") not in {
            "helpdesk",
            "general-purpose",
            "banking",
        }:
            raise refused()
        self.called = True
        return handler(request)
