"""Hosted bootstrap import reads BOOTSTRAP_JSON and never prints credentials."""

import json
from typing import Any

from cryptography.fernet import Fernet
from sqlalchemy import select

from raksha import bootstrap
from raksha.config import settings
from raksha.db import User, make_session_factory
from raksha.security import password_matches, unseal


class FakeMaster:
    def __init__(self) -> None:
        self.client = self

    def close(self) -> None:
        pass

    def call(self, method: str, path: str, token: str) -> dict[str, Any]:
        if path == "/v1/me":
            return {"user_id": "u-" + token, "role": "STANDARD", "status": "ACTIVE"}
        return {"display_name": "Display " + token}


def test_import_from_secret_variable(tmp_path: Any, monkeypatch: Any, capsys: Any) -> None:
    monkeypatch.setenv("DATABASE_URL", "sqlite:///" + str(tmp_path / "b.db"))
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("BOOTSTRAP_FILE", str(tmp_path / "missing.json"))
    payload = {"users": [{"username": "x.y", "password": "pw-secret-1", "token": "tok-secret-1"}]}
    monkeypatch.setenv("BOOTSTRAP_JSON", json.dumps(payload))
    monkeypatch.setattr(bootstrap, "MasterBank", FakeMaster)
    settings.cache_clear()
    try:
        bootstrap.main()
        bootstrap.main()  # idempotent: existing users are skipped
        with make_session_factory()() as db:
            users = list(db.scalars(select(User)))
        assert len(users) == 1
        assert users[0].display_name == "Display tok-secret-1"
        assert password_matches(users[0].password_hash, "pw-secret-1")
        assert unseal(users[0].encrypted_token) == "tok-secret-1"
        out = capsys.readouterr().out
        assert "secret" not in out
    finally:
        settings.cache_clear()
