"""Rule 6.4: give each source file that holds logic a test next to it."""

from __future__ import annotations

import posixpath
import re

from cq_measure.codebase import (
    JAVASCRIPT_LANGUAGES,
    family_of,
    in_migrations,
    is_config_name,
    is_declaration,
    is_framework_file,
    is_test_file,
    is_testish,
    test_subject,
)
from cq_measure.structure.files import normalize
from cq_measure.structure.functions import has_logic
from cq_measure.structure.test_placement.colocation import reported_misplacements
from cq_measure.structure.test_placement.subjects import subject_dirs

EXEMPT_STEMS = frozenset({"__init__", "__main__", "index", "main", "conftest", "setup", "manage"})
_GO_FUNCTION = re.compile(r"^func\s", re.M)


def tested_subjects(workspace) -> set[tuple[str, str]]:
    """Return (directory, normalized subject) for every test file."""
    found = set()
    for source in workspace.sources:
        subject = test_subject(source.path) if is_test_file(source.path) else None
        if subject:
            found.update((directory, normalize(subject)) for directory in subject_dirs(source.path))
    return found


def holds_logic(workspace, source) -> bool:
    """Return True for a file with functions or methods, not only declarations."""
    if source.language == "python":
        tree = workspace.python_tree(source)
        return bool(tree) and has_logic(tree)
    if source.language in JAVASCRIPT_LANGUAGES:
        return bool(workspace.functions(source))
    if source.language == "go":
        return bool(_GO_FUNCTION.search(source.text))
    return False


def _exempt(workspace, source) -> bool:
    if family_of(source.language) not in ("python", "javascript", "go") or is_testish(source.path):
        return True
    if source.stem in EXEMPT_STEMS or is_config_name(source.name) or is_framework_file(source.path):
        return True
    if is_declaration(source.path) or ".stories." in source.name or in_migrations(source.path):
        return True
    return workspace.generated(source)


def check_untested_file(workspace, emit) -> None:
    tested = tested_subjects(workspace)
    misplaced = {path for _test, candidates in reported_misplacements(workspace) for path in candidates}
    for source in workspace.sources:
        if _exempt(workspace, source) or (source.directory, normalize(source.stem)) in tested or source.path in misplaced:
            continue
        if holds_logic(workspace, source):
            emit.flag((source.path, None), f"Holds logic but has no test next to it. Add `{_test_name(source)}`.")


def _test_name(source) -> str:
    if source.language == "python":
        return f"{source.stem}_test.py"
    if source.language == "go":
        return f"{source.stem}_test.go"
    return f"{source.stem}.test{posixpath.splitext(source.name)[1]}"
