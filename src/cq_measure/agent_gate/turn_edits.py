"""Find the files that the agent edited in its last turn, from the Claude Code transcript."""

from __future__ import annotations

import json
from pathlib import Path

EDIT_TOOLS = {"Edit": "file_path", "MultiEdit": "file_path", "Write": "file_path", "NotebookEdit": "notebook_path"}


def files_edited_in_last_turn(transcript: Path) -> list[str]:
    """Return the paths that Edit, Write, MultiEdit, or NotebookEdit changed after the last prompt of the user.

    Subagent entries do not count. An unreadable transcript gives no paths.
    """
    try:
        lines = transcript.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    edited: list[str] = []
    for line in lines:
        entry = _parse(line)
        if entry is None or entry.get("isSidechain"):
            continue
        if _is_prompt(entry):
            edited = []
        edited.extend(_edited_paths(entry))
    return list(dict.fromkeys(edited))


def _parse(line: str) -> dict | None:
    try:
        entry = json.loads(line)
    except json.JSONDecodeError:
        return None
    return entry if isinstance(entry, dict) else None


def _is_prompt(entry: dict) -> bool:
    """A prompt is a user entry with text and no tool result."""
    if entry.get("type") != "user" or entry.get("isMeta"):
        return False
    content = (entry.get("message") or {}).get("content")
    if isinstance(content, str):
        return True
    blocks = content if isinstance(content, list) else []
    return bool(blocks) and not any(isinstance(block, dict) and block.get("type") == "tool_result" for block in blocks)


def _edited_paths(entry: dict) -> list[str]:
    if entry.get("type") != "assistant":
        return []
    content = (entry.get("message") or {}).get("content")
    paths = []
    for block in content if isinstance(content, list) else []:
        if not isinstance(block, dict) or block.get("type") != "tool_use":
            continue
        key = EDIT_TOOLS.get(block.get("name", ""))
        value = (block.get("input") or {}).get(key) if key else None
        if isinstance(value, str):
            paths.append(value)
    return paths
