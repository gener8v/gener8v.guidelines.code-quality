"""The baseline file: the findings that a repository accepted on a date, so that only new ones fail.

Each entry is keyed by path, check, severity, and the message with its numbers
removed. A finding keeps its key when lines move or a measured value changes
inside the same severity. A finding that goes from warn to fail gets a new key,
so it is reported.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

BASELINE_NAME = ".code-quality-baseline.json"
FORMAT_VERSION = 1
_NUMBER = re.compile(r"\d+")

Key = tuple  # (path, fingerprint)


class BaselineError(Exception):
    """The baseline file cannot be read."""


def fingerprint(finding) -> str:
    """Return `<check> <severity>: <message without numbers>`."""
    return f"{finding.check} {finding.severity}: {_NUMBER.sub('#', finding.message)}"


def key_of(finding) -> Key:
    return (finding.path, fingerprint(finding))


def write_baseline(path: Path, findings: list) -> None:
    """Write the findings, grouped by file and counted, in a stable order for diffs."""
    counts = Counter(key_of(finding) for finding in findings)
    by_path: dict[str, dict[str, int]] = {}
    for (file_path, text), count in sorted(counts.items()):
        by_path.setdefault(file_path, {})[text] = count
    data = {"version": FORMAT_VERSION, "findings": by_path}
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def read_baseline(path: Path) -> Counter:
    """Return the count of each recorded key."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise BaselineError(f"cannot read {path.name}: {error.strerror}.") from error
    except json.JSONDecodeError as error:
        raise BaselineError(f"{path.name}: not valid JSON (line {error.lineno}: {error.msg}).") from error
    if not isinstance(data, dict) or data.get("version") != FORMAT_VERSION or not isinstance(data.get("findings"), dict):
        raise BaselineError(f"{path.name}: not a version {FORMAT_VERSION} baseline. Write it again with --write-baseline.")
    counts: Counter = Counter()
    for file_path, entries in data["findings"].items():
        for text, count in entries.items():
            counts[(file_path, text)] = int(count)
    return counts
