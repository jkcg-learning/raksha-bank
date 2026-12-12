"""Check documentation links and basic text hygiene without dependencies."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"\[[^\]\n]*\]\(([^\s)]+)(?:\s+\"[^\"]*\")?\)")
TEXT_SUFFIXES = {".md", ".yml", ".yaml", ".py"}


def main() -> int:
    """Validate tracked-style project text and relative Markdown destinations.

    Returns
    -------
    int
        Zero when checks pass, otherwise one.
    """
    errors: list[str] = []
    documents = 0
    files = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=ROOT
    ).decode().split("\0")
    for path in sorted({ROOT / value for value in files if value}):
        relative = path.relative_to(ROOT)
        if any(part.startswith(".") for part in relative.parts if part != ".github"):
            continue
        if path.is_symlink() or not path.is_file() or path.suffix not in TEXT_SUFFIXES:
            continue
        content = path.read_text(encoding="utf-8")
        if content and not content.endswith("\n"):
            errors.append(f"{relative}: missing final newline")
        for number, line in enumerate(content.splitlines(), start=1):
            if line != line.rstrip():
                errors.append(f"{relative}:{number}: trailing whitespace")
        if path.suffix != ".md":
            continue
        documents += 1
        for match in LINK.finditer(content):
            destination = match.group(1).strip("<>")
            url = urlsplit(destination)
            if url.scheme or url.netloc or not url.path:
                continue
            target = (path.parent / unquote(url.path)).resolve()
            if not target.is_relative_to(ROOT) or "private" in target.relative_to(ROOT).parts or not target.exists():
                errors.append(f"{relative}: invalid local link: {destination}")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"Documentation checks passed ({documents} Markdown files; local paths and text hygiene).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
