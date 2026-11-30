"""A Claude Code Stop hook: measure the files that the agent edited in the turn, and block on new findings.

The hook reads the hook input (JSON) on stdin. It keeps the findings that the
turn caused, in the edited files and in the directories that hold them:

- a finding on a line that differs from the last commit is kept;
- another finding (a file too long, a directory too full, a function whose
  body grew) is kept when a copy of the last commit does not have it, or
  when its measured value grew;
- a dependency that an edited manifest adds is a finding (rule 15.2).

When a kept finding is at or above `agent_gate.block_on`, it prints a `block`
decision with the findings, so that the agent corrects them before it stops.
It blocks only once in a row (`stop_hook_active`), and it never blocks
because of its own error.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from cq_measure.agent_gate.added_dependencies import added_dependencies
from cq_measure.agent_gate.changed_lines import changed_lines
from cq_measure.agent_gate.head_findings import new_or_grown
from cq_measure.agent_gate.turn_edits import files_edited_in_last_turn
from cq_measure.baseline import BASELINE_NAME, BaselineError, compare, read_baseline
from cq_measure.configuration import ConfigError, load_config
from cq_measure.reporting import severity_rank
from cq_measure.runner import run_checks
from cq_measure.workspace import load_workspace

MAX_LISTED = 20


def decide(hook_input: dict) -> dict | None:
    """Return the hook output, or None to let the agent stop."""
    if hook_input.get("stop_hook_active"):
        return None
    root = repository_root(Path(hook_input.get("cwd") or "."))
    edited = _relative_paths(root, files_edited_in_last_turn(Path(hook_input.get("transcript_path") or "")))
    if root is None or not edited:
        return None
    config = load_config(root)
    block_on = config["agent_gate"]["block_on"]
    if block_on == "never":
        return None
    findings = _caused_by_the_turn(root, config, edited)
    blocking = [finding for finding in findings if severity_rank(finding.severity) >= severity_rank(block_on)]
    if not blocking:
        return None
    return {"decision": "block", "reason": _reason(blocking, len(findings) - len(blocking))}


def repository_root(cwd: Path) -> Path | None:
    """Return the root of the git repository that holds `cwd`, or None outside a repository."""
    try:
        result = subprocess.run(["git", "-C", str(cwd), "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=False)
    except OSError:
        return None
    return Path(result.stdout.strip()).resolve() if result.returncode == 0 else None


def _relative_paths(root: Path | None, paths: list[str]) -> list[str]:
    if root is None:
        return []
    resolved = [Path(path).resolve() for path in paths]
    return [path.relative_to(root).as_posix() for path in resolved if path.is_relative_to(root)]


def _caused_by_the_turn(root: Path, config: dict, edited: list[str]) -> list:
    places = set(edited) | _directories_of(edited)
    findings = [finding for finding in _new_findings(root, config) if finding.path in places]
    on_lines, elsewhere = _split_by_changed_lines(root, findings)
    compared = new_or_grown(root, config, elsewhere, edited)
    added = added_dependencies(root, edited) if config["agent_gate"].get("new_dependencies", True) else []
    return on_lines + compared + added


def _directories_of(paths: list[str]) -> set[str]:
    """Return each directory that holds one of the paths, up to the root ("."), as the checks name them."""
    directories = {"."}
    for path in paths:
        directories.update(parent.as_posix() for parent in Path(path).parents if parent.as_posix() != ".")
    return directories


def _split_by_changed_lines(root: Path, findings: list) -> tuple[list, list]:
    """Split the findings into those on lines that differ from the last commit (all lines of a new file) and the others."""
    lines_by_path: dict[str, set[int] | None] = {}
    on_lines, elsewhere = [], []
    for finding in findings:
        if finding.line is None:
            elsewhere.append(finding)
            continue
        if finding.path not in lines_by_path:
            lines_by_path[finding.path] = changed_lines(root, finding.path)
        lines = lines_by_path[finding.path]
        (on_lines if lines is None or finding.line in lines else elsewhere).append(finding)
    return on_lines, elsewhere


def _new_findings(root: Path, config: dict) -> list:
    findings = run_checks(load_workspace(root, config))
    baseline = root / BASELINE_NAME
    if not baseline.is_file():
        return findings
    return compare(findings, read_baseline(baseline), set()).new


def _reason(blocking: list, others: int) -> str:
    lines = [f"cq-measure found {len(blocking)} code-quality finding(s) that your change caused in this turn:"]
    for finding in blocking[:MAX_LISTED]:
        where = finding.path if finding.line is None else f"{finding.path}:{finding.line}"
        lines.append(f"- {where}  rule {finding.rule or '-'}  {finding.check}: {finding.message}")
    if len(blocking) > MAX_LISTED:
        lines.append(f"- and {len(blocking) - MAX_LISTED} more.")
    if others:
        lines.append(f"There are also {others} finding(s) below the blocking severity.")
    lines.append(
        "Correct each finding that your change caused, also when the correction needs a new file. "
        "For example, if your addition makes a file too long, move the code that you added into a new file "
        "named for its concept, with its test next to it. Then run the checks of the project again. "
        "Report a finding to the user instead, with its rule number, only when it was there before your change, "
        "or when the correction needs existing files to move or be renamed (gener8v code-quality rules 8.1 and 8.4)."
    )
    return "\n".join(lines)


def main() -> int:
    try:
        hook_input = json.loads(sys.stdin.read() or "{}")
        output = decide(hook_input if isinstance(hook_input, dict) else {})
    except (BaselineError, ConfigError, OSError, ValueError) as error:
        sys.stderr.write(f"cq-measure stop hook: {error}\n")
        return 0
    if output:
        sys.stdout.write(json.dumps(output))
    return 0
