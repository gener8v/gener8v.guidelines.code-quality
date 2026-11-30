"""Measure the last commit, so that the hook can tell which findings off the changed lines a turn caused.

Some findings cannot be matched to the changed lines: a finding with no line
(a file that is too long, a directory with too many files), and a finding on
a line that the turn did not change (a function whose body grew is reported
on its first line). The hook measures a copy of `HEAD` and keeps such a
finding when the copy does not have it, or when its measured value grew by
`MIN_GROWTH` or more: for example, a long file that the turn made 20 lines
longer, or a full directory that the turn added a file to.
"""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

from cq_measure.baseline import key_of
from cq_measure.runner import run_checks
from cq_measure.workspace import load_workspace

MIN_GROWTH = {"file-lines": 20, "function-lines": 5}
_NUMBER = re.compile(r"\d+")
_QUOTED = re.compile(r"`[^`]*`")


def new_or_grown(root: Path, config: dict, findings: list, edited: list[str]) -> list:
    """Return the findings that the last commit does not have, or that grew. Without a commit, return all of them."""
    if not findings:
        return []
    at_head = findings_at_head(root, config, edited, {finding.check for finding in findings})
    if at_head is None:
        return findings
    before: dict[tuple, list] = {}
    for finding in at_head:
        before.setdefault(key_of(finding), []).append(finding)
    kept = []
    for finding in findings:
        matches = before.get(key_of(finding))
        old = matches.pop(0) if matches else None
        if old is None:
            kept.append(finding)
        elif _growth(finding) - _growth(old) >= MIN_GROWTH.get(finding.check, 1):
            kept.append(replace(finding, message=f"{finding.message} At the last commit: {_growth(old)}."))
    return kept


def _growth(finding) -> int:
    """Return the measured value of a finding: the first number of its message outside `quoted` names, or 0."""
    match = _NUMBER.search(_QUOTED.sub("", finding.message))
    return int(match.group()) if match else 0


def findings_at_head(root: Path, config: dict, edited: list[str], checks: set[str]) -> list | None:
    """Return the findings of the given checks on a copy of `HEAD`, or None when there is no commit or git fails."""
    with tempfile.TemporaryDirectory(prefix="cq-head-") as directory:
        copy = Path(directory)
        if not _extract_head(root, copy):
            return None
        with _typescript_of(root, edited):
            return run_checks(load_workspace(copy, config), checks)


def _extract_head(root: Path, destination: Path) -> bool:
    try:
        archive = subprocess.Popen(["git", "-C", str(root), "archive", "--format=tar", "HEAD"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        extract = subprocess.run(["tar", "-x", "-C", str(destination)], stdin=archive.stdout, capture_output=True, check=False)
        archive.stdout.close()
        return archive.wait() == 0 and extract.returncode == 0
    except OSError:
        return False


@contextmanager
def _typescript_of(root: Path, edited: list[str]):
    """Measure the copy with the TypeScript package of the repository, because the copy has no node_modules."""
    package = None if os.environ.get("CQ_TYPESCRIPT") else _typescript_package(root, edited)
    if package is None:
        yield
        return
    os.environ["CQ_TYPESCRIPT"] = str(package)
    try:
        yield
    finally:
        del os.environ["CQ_TYPESCRIPT"]


def _typescript_package(root: Path, edited: list[str]) -> Path | None:
    for path in [*edited, "."]:
        directory = (root / path).parent if path != "." else root
        while directory == root or root in directory.parents:
            package = directory / "node_modules" / "typescript"
            if (package / "package.json").is_file():
                return package
            if directory == root:
                break
            directory = directory.parent
    return None
