"""Split the findings into new ones and ones that the baseline already records."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from cq_measure.baseline.recorded_findings import key_of


@dataclass
class Comparison:
    """`new` findings fail as usual; `known` ones are in the baseline; `gone` counts baseline entries now fixed."""

    new: list = field(default_factory=list)
    known: list = field(default_factory=list)
    gone: int = 0


def compare(findings: list, recorded: Counter, checks_run: set[str]) -> Comparison:
    """Match each finding against one recorded entry with the same key.

    `checks_run` limits `gone` to the checks that ran, so that `--only` does
    not count the entries of other checks as fixed.
    """
    remaining = Counter(recorded)
    result = Comparison()
    for finding in findings:
        key = key_of(finding)
        if remaining[key] > 0:
            remaining[key] -= 1
            result.known.append(finding)
        else:
            result.new.append(finding)
    result.gone = sum(count for (_path, text), count in remaining.items() if text.split(" ", 1)[0] in checks_run)
    return result
