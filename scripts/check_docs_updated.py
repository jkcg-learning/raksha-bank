"""Require pull requests that change behavior to update shared documentation.

Every coding agent and teammate follows AGENTS.md and docs/. A change to code,
contracts, containers, CI or commands must update those instructions in the
same pull request, or state why none are needed with a line in the pull
request body that begins ``Docs: not needed``.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys

BEHAVIOR_PREFIXES = (
    "backend/",
    "frontend/",
    "contracts/",
    "e2e/",
    "scripts/",
    ".github/workflows/",
)
BEHAVIOR_FILES = {"compose.yaml", "Makefile"}
DOC_PREFIXES = ("docs/",)
DOC_FILES = {"AGENTS.md", "README.md", "CONTRIBUTING.md", "SECURITY.md", "CLAUDE.md"}
OPT_OUT = re.compile(r"^\s*Docs:\s*not needed\b.+", re.IGNORECASE | re.MULTILINE)


def changed_files(base: str) -> list[str]:
    """List paths changed between the merge base with ``base`` and HEAD.

    Parameters
    ----------
    base : str
        Git ref of the pull request's base branch.

    Returns
    -------
    list[str]
        Repository-relative changed paths.
    """
    output = subprocess.check_output(["git", "diff", "--name-only", f"{base}...HEAD"])
    return [line for line in output.decode().splitlines() if line]


def main() -> int:
    """Fail when behavior changes arrive without documentation changes.

    Returns
    -------
    int
        Zero when documentation is updated or explicitly waived, otherwise one.
    """
    base = os.environ.get("BASE_REF", "origin/main")
    files = changed_files(base)
    behavior = [
        f for f in files if f.startswith(BEHAVIOR_PREFIXES) or f in BEHAVIOR_FILES
    ]
    docs = [f for f in files if f.startswith(DOC_PREFIXES) or f in DOC_FILES]
    if not behavior or docs:
        print(f"Documentation gate passed ({len(behavior)} behavior, {len(docs)} doc files).")
        return 0
    if OPT_OUT.search(os.environ.get("PR_BODY", "")):
        print("Documentation gate waived by a 'Docs: not needed' line in the PR body.")
        return 0
    print("Behavior changed without a documentation update:", file=sys.stderr)
    for path in behavior:
        print(f"  {path}", file=sys.stderr)
    print(
        "Update AGENTS.md, docs/HANDOFF.md or the relevant doc in this PR, or add a line "
        "'Docs: not needed - <reason>' to the PR body.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
