"""Measure the last commit, so that the hook can tell which whole-file findings a turn caused.

A finding with no line (a file that is too long, a directory with too many
files) cannot be matched to the changed lines. The hook measures a copy of
`HEAD` and keeps such a finding only when the copy does not have it.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
from collections import Counter
from contextlib import contextmanager
from pathlib import Path

from cq_measure.baseline import compare, key_of
from cq_measure.runner import run_checks
from cq_measure.workspace import load_workspace


def not_in_last_commit(root: Path, config: dict, findings: list, edited: list[str]) -> list:
    """Return the findings that the last commit does not have. Without a commit, return all of them."""
    if not findings:
        return []
    at_head = findings_at_head(root, config, edited, {finding.check for finding in findings})
    if at_head is None:
        return findings
    return compare(findings, Counter(key_of(finding) for finding in at_head), set()).new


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
