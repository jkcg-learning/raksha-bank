"""Prepare private local config without printing, copying, or inventing credentials."""

import json
import os
from pathlib import Path

from cryptography.fernet import Fernet
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
values = dict(dotenv_values(ROOT / ".env.example"))
values.update(dotenv_values(ROOT / ".env"))
values["TOKEN_ENCRYPTION_KEY"] = values.get("TOKEN_ENCRYPTION_KEY") or Fernet.generate_key().decode()
bootstrap = ROOT / "private/bootstrap.json"
if bootstrap.exists() and not values.get("MASTER_SYSTEM_TOKEN"):
    values["MASTER_SYSTEM_TOKEN"] = json.loads(bootstrap.read_text())["system_token"]
path = ROOT / ".env"
path.write_text("\n".join(f"{key}={value or ''}" for key, value in values.items()) + "\n")
os.chmod(path, 0o600)
print("Local .env ready. Credentials were not printed. Keep its encryption key stable.")
