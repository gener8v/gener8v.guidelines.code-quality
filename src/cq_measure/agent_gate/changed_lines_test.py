import subprocess
import unittest

from cq_measure.agent_gate.changed_lines import changed_lines
from cq_measure.testing import fixture_repo


def _git(root, *args):
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.test", *args], check=True, capture_output=True)


class ChangedLinesTest(unittest.TestCase):
    def test_lines_changed_since_the_commit(self):
        with fixture_repo({"a.py": "a = 1\nb = 2\nc = 3\n"}) as root:
            _git(root, "init", "-q")
            _git(root, "add", ".")
            _git(root, "commit", "-q", "-m", "x")
            (root / "a.py").write_text("a = 1\nb = 20\nc = 3\nd = 4\n")
            self.assertEqual(changed_lines(root, "a.py"), {2, 4})
            (root / "new.py").write_text("x = 1\n")
            self.assertIsNone(changed_lines(root, "new.py"))

    def test_a_repository_with_no_commit_has_only_new_lines(self):
        with fixture_repo({"a.py": "a = 1\n"}) as root:
            _git(root, "init", "-q")
            self.assertIsNone(changed_lines(root, "a.py"))


if __name__ == "__main__":
    unittest.main()
