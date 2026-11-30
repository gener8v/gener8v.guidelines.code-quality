import unittest

from cq_measure.testing import findings_for

PY = """try:
    run()
except ValueError:
    pass
try:
    run()
except:
    log()
try:
    run()
except:
    cleanup()
    raise
try:
    run()
except OSError as error:
    log(error)
"""

TS = """try { run(); } catch (e) { /* ignore */ }
try { run(); } catch { }
load().catch(() => {});
load().catch(() => null);
load().catch((e) => report(e));
try { run(); } catch (e) { report(e); }
"""


class SwallowedErrorTest(unittest.TestCase):
    def test_python(self):
        found = findings_for({"a.py": PY}, "swallowed-error")
        self.assertEqual([(f.line, f.severity) for f in found], [(3, "fail"), (7, "fail")])

    def test_a_named_error_with_a_reason_is_allowed(self):
        explained = (
            "try:\n    load()\nexcept FileNotFoundError:\n    pass  # The first run has no cache.\n"
            "try:\n    load()\nexcept (KeyError, json.JSONDecodeError):\n    # A bad entry is rebuilt on the next write.\n    pass\n"
        )
        self.assertEqual(findings_for({"src/a.py": explained}, "swallowed-error"), [])

    def test_broad_or_unexplained_handlers_still_fail(self):
        broad = (
            "try:\n    load()\nexcept Exception:\n    pass  # Never fail here.\n"
            "try:\n    load()\nexcept FileNotFoundError:\n    pass\n"
        )
        self.assertEqual([f.line for f in findings_for({"src/a.py": broad}, "swallowed-error")], [3, 7])

    def test_test_files_get_a_warning(self):
        found = findings_for({"a.test.ts": "afterEach(() => rm(dir).catch(() => {}));\n", "b_test.py": PY}, "swallowed-error")
        self.assertEqual({f.severity for f in found}, {"warn"})
        self.assertEqual(len(found), 3)

    def test_typescript(self):
        self.assertEqual([f.line for f in findings_for({"a.ts": TS}, "swallowed-error")], [1, 2, 3, 4])


if __name__ == "__main__":
    unittest.main()
