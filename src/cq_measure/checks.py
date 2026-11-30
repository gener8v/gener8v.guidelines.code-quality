"""All checks, keyed by check id, in the order of the guidelines."""

from cq_measure.behavior import CHECKS as BEHAVIOR_CHECKS
from cq_measure.reporting import check_suppression_reason
from cq_measure.structure import CHECKS as STRUCTURE_CHECKS

CHECKS = {
    **STRUCTURE_CHECKS,
    **BEHAVIOR_CHECKS,
    "suppression-reason": check_suppression_reason,
}

# The checks whose findings in a file depend only on that file and the configuration.
# The others read the whole repository: the import graph, the directories, other
# classes, sibling tests, or the names that other files use.
PER_FILE_CHECKS = frozenset({
    "file-lines", "one-concept", "name-matches-export",
    "function-lines", "nesting", "complexity", "params", "flag-param",
    "class-methods", "interface-size", "pass-through", "impl-naming",
    "commented-code", "type-escape", "swallowed-error", "todo-without-issue",
    "secret-literal", "debug-output", "suppression-reason",
})
