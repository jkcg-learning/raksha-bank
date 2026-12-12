"""Shared test defaults."""

from typing import Any

import pytest


@pytest.fixture(autouse=True)
def classifier_engine_by_default(request: Any, monkeypatch: Any) -> None:
    """Older chat tests stub the one-call classifier. Agent tests opt in with @pytest.mark.agent."""
    if "agent" not in request.keywords:
        monkeypatch.setenv("CHAT_ENGINE", "classifier")
