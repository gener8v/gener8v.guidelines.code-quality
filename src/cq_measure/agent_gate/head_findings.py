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

import re
import tempfile
from dataclasses import replace
from pathlib import Path

from cq_measure.agent_gate.committed_files import (
    cache_key,
    extract_head,
    head_commit,
    read_cache,
    typescript_of,
    write_cache,
    write_committed,
)
from cq_measure.baseline import key_of
from cq_measure.checks import PER_FILE_CHECKS
from cq_measure.runner import run_checks
from cq_measure.workspace import Workspace, load_workspace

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
    """Return the findings of the given checks at `HEAD`, or None when there is no commit or git fails.

    The cross-file findings come from the cache, or from a copy of the whole
    commit. The per-file findings come from the committed versions of the
    edited files only.
    """
    commit = head_commit(root)
    if commit is None:
        return None
    with typescript_of(root, edited):
        cross_file = _cross_file_at_head(root, config, commit, checks - PER_FILE_CHECKS)
        if cross_file is None:
            return None
        per_file = _per_file_at_head(root, config, edited, checks & PER_FILE_CHECKS) if checks & PER_FILE_CHECKS else []
    return [finding for finding in cross_file + per_file if finding.check in checks]


def _cross_file_at_head(root: Path, config: dict, commit: str, checks: set[str]) -> list | None:
    """Return the findings of the cross-file checks at `HEAD`: from the cache, or measured on a copy of the commit."""
    key = cache_key(commit, config)
    by_check = read_cache(root, key)
    missing = checks - set(by_check)
    if missing:
        with tempfile.TemporaryDirectory(prefix="cq-head-") as directory:
            copy = Path(directory)
            if not extract_head(root, copy):
                return None
            measured = run_checks(load_workspace(copy, config), missing)
        by_check.update({check: [finding for finding in measured if finding.check == check] for check in missing})
        write_cache(root, key, by_check)
    return [finding for check in checks for finding in by_check[check]]


def _per_file_at_head(root: Path, config: dict, edited: list[str], checks: set[str]) -> list:
    with tempfile.TemporaryDirectory(prefix="cq-head-files-") as directory:
        copy = Path(directory)
        return run_checks(Workspace(copy, config, write_committed(root, edited, copy)), checks)
