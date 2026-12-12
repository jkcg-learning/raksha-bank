"""Check publishable source and browser artifacts without printing secret values."""

import argparse
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATTERNS = [re.compile(rb"\bmb[su]-[a-z2-9]{4}-[a-z2-9]{4}-[a-z2-9]{4}\b"), re.compile(rb"\bmstrl_[A-Za-z0-9_]{16,200}\b")]


def main() -> int:
    """Reject credential patterns and known local secrets in publishable files."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staged", action="store_true")
    staged = parser.parse_args().staged
    command = ["git", "ls-files", "--cached", "-z"] if staged else ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"]
    files = subprocess.check_output(command, cwd=ROOT).decode().split("\0")
    env = ROOT / ".env"
    values = dict(line.split("=", 1) for line in env.read_text().splitlines() if "=" in line and not line.lstrip().startswith("#")) if env.exists() else {}
    secrets = [value.strip().strip("\"'" ).encode() for key, value in values.items() if value and ("KEY" in key or "TOKEN" in key)]
    bootstrap = ROOT / "private/bootstrap.json"
    if bootstrap.exists():
        data = json.loads(bootstrap.read_text())
        secrets.append(data["system_token"].encode())
        for user in data["users"]:
            secrets.extend([user["password"].encode(), user["token"].encode()])
    violations = []
    for name in sorted(set(filter(None, files))):
        path = ROOT / name
        if not path.is_file():
            continue
        content = subprocess.check_output(["git", "show", ":" + name], cwd=ROOT) if staged else path.read_bytes()
        if any(pattern.search(content) for pattern in PATTERNS) or any(value in content for value in secrets):
            violations.append(name)
    for path in (ROOT / "frontend/dist").rglob("*"):
        if path.is_file():
            content = path.read_bytes()
            if any(pattern.search(content) for pattern in PATTERNS) or any(value in content for value in secrets):
                violations.append(str(path.relative_to(ROOT)))
    if violations:
        print("Secret check failed for: " + ", ".join(violations))
        return 1
    print("Secret check passed for source and available browser artifacts. No credential values printed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
