"""Rule 4.1: keep functions short."""

from __future__ import annotations

import re

from cq_measure.structure.functions.each_function import each_function

# The callback of a suite is a container for tests, not one function: `describe`,
# `test.describe.only`, `describe.each`, `context`, `suite`, `feature`, `scenario`.
SUITE_CALLBACKS = re.compile(r"^(?:(?:test\.)?(?:describe|context|suite)(?:\.\w+)*|feature|scenario) callback$", re.I)


def check_function_lines(workspace, emit) -> None:
    for source, function in each_function(workspace):
        if SUITE_CALLBACKS.match(function.name):
            continue
        text = (f"`{function.name}` is {function.lines} lines long", "Extract each step into a function named for what it does.")
        emit.measure((source.path, function.line), function.lines, text)
