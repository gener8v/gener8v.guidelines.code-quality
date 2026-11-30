import unittest
from unittest.mock import patch

from cq_measure.testing import findings_for


def _long_function(lines):
    return "def big():\n" + "".join(f"    x{i} = {i}\n" for i in range(lines))


class FunctionLinesTest(unittest.TestCase):
    def test_thresholds(self):
        found = findings_for({"a.py": _long_function(41), "b.py": _long_function(81), "c.py": _long_function(40)}, "function-lines")
        self.assertEqual([(f.path, f.severity) for f in found], [("a.py", "warn"), ("b.py", "fail")])

    def test_typescript(self):
        body = "".join(f"  const x{i} = {i};\n" for i in range(45))
        found = findings_for({"a.ts": f"export function big() {{\n{body}}}\n"}, "function-lines")
        self.assertEqual([(f.line, f.severity) for f in found], [(1, "warn")])

    def test_suite_callbacks_are_containers_but_test_bodies_are_not(self):
        body = "".join(f"  run({i});\n" for i in range(45))
        containers = ["test.describe", "test.describe.serial", "describe.only", "describe.skip", "feature"]
        files = {f"c{n}.test.ts": f"{name}('x', () => {{\n{body}}});\n" for n, name in enumerate(containers)}
        self.assertEqual(findings_for(files, "function-lines"), [])
        found = findings_for({"it.test.ts": f"it('x', () => {{\n{body}}});\n"}, "function-lines")
        self.assertEqual([f.severity for f in found], ["warn"])


    def test_comment_only_lines_do_not_count(self):
        comments = "".join(f"    # step {i}\n" for i in range(50))
        python = "def f():\n" + comments + "    return 1\n"
        self.assertEqual(findings_for({"src/a.py": python}, "function-lines"), [])
        script = "export function f() {\n" + comments.replace("#", "//") + "  /* a\n     b */\n  return 1;\n}\n"
        with patch.dict("os.environ", {"CQ_TYPESCRIPT": "off"}):
            self.assertEqual(findings_for({"src/a.ts": script}, "function-lines"), [])

if __name__ == "__main__":
    unittest.main()
