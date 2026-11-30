import unittest
from dataclasses import replace

from cq_measure.agent_gate.head_findings import new_or_grown
from cq_measure.configuration import load_defaults
from cq_measure.testing import commit_all, findings_for, fixture_repo

LONG = "x = 1\n" * 501


def _too_long(path):
    [finding] = findings_for({"a.py": LONG}, "file-lines")
    return replace(finding, path=path)


class HeadFindingsTest(unittest.TestCase):
    def test_keeps_only_what_the_last_commit_does_not_have(self):
        with fixture_repo({"src/old.py": LONG, "src/new.py": "x = 1\n"}) as root:
            commit_all(root)
            findings = [_too_long("src/old.py"), _too_long("src/new.py")]
            kept = new_or_grown(root, load_defaults(), findings, ["src/old.py", "src/new.py"])
        self.assertEqual([finding.path for finding in kept], ["src/new.py"])

    def test_keeps_a_finding_that_grew(self):
        middle = "x = 1\n" * 350
        with fixture_repo({"src/a.py": middle, "src/b.py": middle}) as root:
            commit_all(root)
            (root / "src" / "a.py").write_text(middle + "y = 2\n" * 25)
            (root / "src" / "b.py").write_text(middle + "y = 2\n" * 5)
            measured = findings_for({"src/a.py": middle + "y = 2\n" * 25, "src/b.py": middle + "y = 2\n" * 5}, "file-lines")
            kept = new_or_grown(root, load_defaults(), measured, ["src/a.py", "src/b.py"])
        self.assertEqual([finding.path for finding in kept], ["src/a.py"])
        self.assertTrue(kept[0].message.endswith("At the last commit: 350."))

    def test_without_a_commit_keeps_everything(self):
        with fixture_repo({"src/a.py": LONG}) as root:
            findings = [_too_long("src/a.py")]
            self.assertEqual(new_or_grown(root, load_defaults(), findings, ["src/a.py"]), findings)
            self.assertEqual(new_or_grown(root, load_defaults(), [], ["src/a.py"]), [])


if __name__ == "__main__":
    unittest.main()
