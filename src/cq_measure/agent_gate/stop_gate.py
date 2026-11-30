"""A Claude Code Stop hook: measure the files that the agent edited in the turn, and block on new findings.

The hook reads the hook input (JSON) on stdin. When the files that the agent
edited have new findings at or above `agent_gate.block_on` (on a changed
line, or for the whole file), it prints a
`block` decision with the findings, so that the agent corrects them before it
stops. It blocks only once in a row (`stop_hook_active`), and it never blocks
because of its own error.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from cq_measure.agent_gate.changed_lines import changed_lines
from cq_measure.agent_gate.turn_edits import files_edited_in_last_turn
from cq_measure.baseline import BASELINE_NAME, BaselineError, compare, read_baseline
from cq_measure.configuration import ConfigError, load_config
from cq_measure.reporting import severity_rank
from cq_measure.runner import keep_paths, run_checks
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
    threshold = severity_rank(config["agent_gate"]["block_on"])
    findings = _in_changed_lines(root, keep_paths(_new_findings(root, config), edited))
    blocking = [finding for finding in findings if severity_rank(finding.severity) >= threshold]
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


def _in_changed_lines(root: Path, findings: list) -> list:
    """Keep the findings of the whole file, and the line findings on lines that differ from the last commit."""
    lines_by_path: dict[str, set[int] | None] = {}
    kept = []
    for finding in findings:
        if finding.path not in lines_by_path:
            lines_by_path[finding.path] = changed_lines(root, finding.path)
        lines = lines_by_path[finding.path]
        if finding.line is None or lines is None or finding.line in lines:
            kept.append(finding)
    return kept


def _new_findings(root: Path, config: dict) -> list:
    findings = run_checks(load_workspace(root, config))
    baseline = root / BASELINE_NAME
    if not baseline.is_file():
        return findings
    return compare(findings, read_baseline(baseline), set()).new


def _reason(blocking: list, others: int) -> str:
    lines = [f"cq-measure found {len(blocking)} code-quality finding(s) in the files that you edited in this turn:"]
    for finding in blocking[:MAX_LISTED]:
        where = finding.path if finding.line is None else f"{finding.path}:{finding.line}"
        lines.append(f"- {where}  rule {finding.rule or '-'}  {finding.check}: {finding.message}")
    if len(blocking) > MAX_LISTED:
        lines.append(f"- and {len(blocking) - MAX_LISTED} more.")
    if others:
        lines.append(f"There are also {others} warn finding(s) in these files.")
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
