"""Rule 12.1: do not swallow errors."""

from __future__ import annotations

import ast
import re

from cq_measure.codebase import JAVASCRIPT_LANGUAGES, is_testish

_EMPTY_CATCH = re.compile(r"\bcatch\s*(?:\([^()]*\))?\s*\{\s*\}")
_NOOP_PROMISE_CATCH = re.compile(
    r"\.catch\(\s*(?:async\s*)?(?:\(\s*[\w$]*\s*(?::\s*[\w$]+)?\s*\)|[\w$]+)\s*=>\s*(?:\{\s*\}|null|undefined|void\s+0)\s*\)"
    r"|\.catch\(\s*function\s*\([^()]*\)\s*\{\s*\}\s*\)"
)
NOOP_STATEMENTS = (ast.Pass, ast.Continue)
BROAD_ERRORS = {"Exception", "BaseException"}


def python_swallows(tree: ast.AST, comment_lines: frozenset[int] = frozenset()) -> list[tuple[int, str]]:
    """Return (line, message) for empty handlers and bare `except:` clauses that do not re-raise.

    An empty handler that names a specific error type and holds a comment (the reason) is not a finding.
    """
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.ExceptHandler):
            continue
        if all(_is_noop(statement) for statement in node.body):
            if _explained(node, comment_lines):
                continue
            found.append((node.lineno, "The `except` block does nothing, so the error disappears."))
        elif node.type is None and not _reraises(node):
            found.append((node.lineno, "A bare `except:` catches every error, including interrupts."))
    return found


def _explained(handler: ast.ExceptHandler, comment_lines: frozenset[int]) -> bool:
    """Return True for a handler of named, specific error types with a comment on one of its lines."""
    names = _error_names(handler.type)
    if not names or names & BROAD_ERRORS:
        return False
    return any(line in comment_lines for line in range(handler.lineno, (handler.end_lineno or handler.lineno) + 1))


def _error_names(node) -> set[str]:
    """Return the names of the caught error types (`OSError`, `json.JSONDecodeError` → `JSONDecodeError`)."""
    nodes = node.elts if isinstance(node, ast.Tuple) else [node] if node is not None else []
    names = set()
    for item in nodes:
        if isinstance(item, ast.Name):
            names.add(item.id)
        elif isinstance(item, ast.Attribute):
            names.add(item.attr)
    return names


def _is_noop(statement) -> bool:
    if isinstance(statement, NOOP_STATEMENTS):
        return True
    return isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Constant) and statement.value.value is Ellipsis


def _reraises(handler: ast.ExceptHandler) -> bool:
    return any(isinstance(node, ast.Raise) and node.exc is None for node in ast.walk(handler))


def javascript_swallows(scan) -> list[tuple[int, str]]:
    found = [(scan.line_of(m.start()), "The `catch` block is empty, so the error disappears.") for m in _EMPTY_CATCH.finditer(scan.code)]
    found += [(scan.line_of(m.start()), "The `.catch()` handler does nothing, so the error disappears.") for m in _NOOP_PROMISE_CATCH.finditer(scan.code)]
    return found


def check_swallowed_error(workspace, emit) -> None:
    advice = "Handle it, log it with context, or let it propagate."
    for source in workspace.sources:
        if workspace.generated(source):
            continue
        if source.language == "python":
            tree = workspace.python_tree(source)
            comment_lines = frozenset(comment.line for comment in workspace.comments(source))
            found = python_swallows(tree, comment_lines) if tree else []
        elif source.language in JAVASCRIPT_LANGUAGES:
            found = javascript_swallows(workspace.scan(source))
        else:
            continue
        for line, message in found:
            emit.flag((source.path, line), f"{message} {advice}", test=is_testish(source.path))
