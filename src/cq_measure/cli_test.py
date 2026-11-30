import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout

from cq_measure.cli import list_checks, main
from cq_measure.configuration import load_defaults
from cq_measure.testing import fixture_repo

LONG = "x = 1\n" * 501


def _run(args):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


class CliTest(unittest.TestCase):
    def test_exit_codes_follow_fail_on(self):
        with fixture_repo({"src/a.py": LONG}) as root:
            self.assertEqual(_run([str(root), "--only", "file-lines"])[0], 1)
            self.assertEqual(_run([str(root), "--only", "file-lines", "--fail-on", "never"])[0], 0)

    def test_json_and_paths(self):
        with fixture_repo({"src/a.py": LONG, "lib/b.py": LONG}) as root:
            code, out, _err = _run([str(root), "--only", "file-lines", "--format", "json", "--paths", "lib"])
        self.assertEqual([f["path"] for f in json.loads(out)["findings"]], ["lib/b.py"])
        self.assertEqual(code, 1)

    def test_usage_errors_exit_2(self):
        with fixture_repo({".code-quality.json": "{"}) as root:
            code, _out, err = _run([str(root)])
        self.assertEqual(code, 2)
        self.assertIn("not valid JSON", err)
        self.assertEqual(_run(["/no/such/dir"])[0], 2)
        with fixture_repo({"a.py": ""}) as root:
            self.assertEqual(_run([str(root), "--only", "nope"])[0], 2)

    def test_list_checks(self):
        listing = list_checks(load_defaults())
        self.assertIn("file-lines", listing)
        self.assertIn("tests: warn > 500", listing)


    def test_baseline_accepts_recorded_findings_and_fails_new_ones(self):
        with fixture_repo({"src/a.py": LONG}) as root:
            self.assertEqual(_run([str(root), "--only", "file-lines", "--write-baseline"])[0], 2)
            code, out, _err = _run([str(root), "--write-baseline"])
            self.assertEqual(code, 0)
            self.assertIn("to .code-quality-baseline.json", out)
            code, out, _err = _run([str(root), "--only", "file-lines"])
            self.assertEqual(code, 0)
            self.assertIn("1 more findings are in .code-quality-baseline.json", out)
            (root / "src" / "b.py").write_text(LONG)
            code, out, _err = _run([str(root), "--only", "file-lines"])
            self.assertEqual(code, 1)
            self.assertIn("src/b.py", out)
            self.assertNotIn("src/a.py ", out)
            self.assertEqual(_run([str(root), "--only", "file-lines", "--no-baseline", "--format", "json"])[0], 1)

    def test_baseline_reports_fixed_findings(self):
        with fixture_repo({"src/a.py": LONG}) as root:
            _run([str(root), "--write-baseline"])
            (root / "src" / "a.py").write_text("x = 1\n")
            code, out, _err = _run([str(root), "--only", "file-lines"])
        self.assertEqual(code, 0)
        self.assertIn("1 of its findings are fixed", out)

    def test_missing_named_baseline_is_a_usage_error(self):
        with fixture_repo({"src/a.py": ""}) as root:
            code, _out, err = _run([str(root), "--baseline", "nope.json"])
        self.assertEqual(code, 2)
        self.assertIn("cannot read nope.json", err)

    def test_sarif(self):
        with fixture_repo({"src/a.py": LONG}) as root:
            code, out, _err = _run([str(root), "--only", "file-lines", "--format", "sarif"])
        result = json.loads(out)["runs"][0]["results"][0]
        self.assertEqual((code, result["ruleId"], result["level"]), (1, "file-lines", "error"))

if __name__ == "__main__":
    unittest.main()
