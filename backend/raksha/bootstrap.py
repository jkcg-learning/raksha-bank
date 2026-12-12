"""Import organizer-supplied credentials from an ignored local file or a temporary secret."""

import json
from pathlib import Path

from sqlalchemy import select

from .config import settings
from .db import Base, User, make_session_factory
from .master import MasterBank, normalize_role
from .security import password_hash, seal


def main() -> None:
    """Validate original identities with read-only calls and encrypt their tokens."""
    config = settings()
    path = Path(config.bootstrap_file)
    secret = config.bootstrap_json.get_secret_value()
    if secret:
        source = json.loads(secret)
    elif path.exists():
        source = json.loads(path.read_text())
    else:
        print("No bootstrap source; existing database identities are unchanged.")
        return
    factory = make_session_factory()
    Base.metadata.create_all(factory.kw["bind"])
    master = MasterBank()
    imported = 0
    with factory() as db:
        for item in source["users"]:
            existing = db.scalar(select(User).where(User.username == item["username"]))
            if existing and existing.role in {"client", "advisor", "admin"}:
                continue
            identity = master.call("GET", "/v1/me", item["token"])
            name = item["username"].replace(".", " ").title()
            if normalize_role(identity["role"]) == "client":
                profile = master.call(
                    "GET", f"/v1/users/{identity['user_id']}/profile", item["token"]
                )
                name = profile["display_name"]
            if existing:
                existing.role = normalize_role(identity["role"])
                existing.display_name = name
                imported += 1
                continue
            db.add(
                User(
                    id=identity["user_id"],
                    username=item["username"],
                    display_name=name,
                    role=normalize_role(identity["role"]),
                    password_hash=password_hash(item["password"]),
                    encrypted_token=seal(item["token"]),
                    original=True,
                )
            )
            imported += 1
        db.commit()
    master.client.close()
    print(f"Imported {imported} original identities. No credentials printed.")


if __name__ == "__main__":
    main()
