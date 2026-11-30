import unittest
from collections import Counter

from cq_measure.baseline.comparison import compare
from cq_measure.baseline.recorded_findings import key_of
from cq_measure.reporting import Finding


def _long(lines: int, severity: str = "warn") -> Finding:
    limit = 300 if severity == "warn" else 500
    return Finding("src/a.py", None, "1.1", "file-lines", severity, f"{lines} non-blank lines; {severity} above {limit}.")


PRINT = Finding("src/b.py", 4, "18.4", "debug-output", "warn", "`print` call.")


class CompareTest(unittest.TestCase):
    def test_known_finding_survives_a_changed_value_and_line(self):
        recorded = Counter([key_of(_long(341)), key_of(PRINT)])
        moved = Finding("src/b.py", 40, "18.4", "debug-output", "warn", "`print` call.")
        result = compare([_long(360), moved], recorded, {"file-lines", "debug-output"})
        self.assertEqual((len(result.new), len(result.known), result.gone), (0, 2, 0))

    def test_a_warn_that_becomes_a_fail_is_new(self):
        result = compare([_long(520, "fail")], Counter([key_of(_long(341))]), {"file-lines"})
        self.assertEqual(result.new, [_long(520, "fail")])
        self.assertEqual(result.gone, 1)

    def test_a_second_copy_is_new_and_gone_counts_only_checks_that_ran(self):
        result = compare([PRINT, PRINT], Counter([key_of(PRINT), key_of(_long(341))]), {"debug-output"})
        self.assertEqual((len(result.new), len(result.known), result.gone), (1, 1, 0))


if __name__ == "__main__":
    unittest.main()
