"""Find the lines of a file that differ from the last commit, from `git diff`."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

_HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", re.MULTILINE)


def changed_lines(root: Path, path: str) -> set[int] | None:
    """Return the changed line numbers of `path`, or None when every line is new (a file with no commit)."""
    diff = _git(root, "diff", "--no-color", "--unified=0", "HEAD", "--", path)
    if diff is None or not _git(root, "ls-files", "--", path):
        return None
    lines: set[int] = set()
    for match in _HUNK.finditer(diff):
        start, count = int(match.group(1)), int(match.group(2) or 1)
        lines.update(range(start, start + count))
    return lines


def _git(root: Path, *args: str) -> str | None:
    """Return the output of git, or None when git fails (for example, a repository with no commit)."""
    try:
        result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=False)
    except OSError:
        return None
    return result.stdout if result.returncode == 0 else None
