import io
import json
import subprocess
import unittest
from contextlib import redirect_stdout

from cq_measure.agent_gate.stop_gate import decide
from cq_measure.cli import main as measure_main
from cq_measure.testing import fixture_repo

LONG = "x = 1\n" * 501


def _git_init(root):
    subprocess.run(["git", "init", "-q", str(root)], check=True)


def _hook_input(root, edited, active=False):
    entries = [{"type": "user", "message": {"content": "go"}}]
    entries += [{"type": "assistant", "message": {"content": [
        {"type": "tool_use", "name": "Write", "input": {"file_path": str(root / path)}}]}} for path in edited]
    transcript = root / ".transcript.jsonl"
    transcript.write_text("\n".join(json.dumps(entry) for entry in entries), encoding="utf-8")
    return {"cwd": str(root), "transcript_path": str(transcript), "stop_hook_active": active}


class StopGateTest(unittest.TestCase):
    def test_blocks_on_a_fail_in_an_edited_file(self):
        with fixture_repo({"src/a.py": LONG, "src/b.py": LONG}) as root:
            _git_init(root)
            output = decide(_hook_input(root, ["src/a.py"]))
        self.assertEqual(output["decision"], "block")
        self.assertIn("src/a.py  rule 1.1  file-lines", output["reason"])
        self.assertNotIn("src/b.py", output["reason"])
        self.assertIn("also when the correction needs a new file", output["reason"])

    def test_lets_the_agent_stop(self):
        with fixture_repo({"src/a.py": LONG, "src/b.py": "x = 1\n"}) as root:
            _git_init(root)
            self.assertIsNone(decide(_hook_input(root, ["src/b.py"])))
            self.assertIsNone(decide(_hook_input(root, ["src/a.py"], active=True)))
            self.assertIsNone(decide(_hook_input(root, [])))

    def test_obeys_block_on_and_the_baseline(self):
        config = json.dumps({"agent_gate": {"block_on": "never"}})
        with fixture_repo({"src/a.py": LONG, ".code-quality.json": config}) as root:
            _git_init(root)
            self.assertIsNone(decide(_hook_input(root, ["src/a.py"])))
        with fixture_repo({"src/a.py": LONG}) as root:
            _git_init(root)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(measure_main([str(root), "--write-baseline"]), 0)
            self.assertIsNone(decide(_hook_input(root, ["src/a.py"])))

    def test_an_old_finding_on_an_unchanged_line_does_not_block(self):
        swallowed = "def f():\n    try:\n        g()\n    except Exception:\n        pass\n"
        with fixture_repo({"src/a.py": swallowed}) as root:
            _git_init(root)
            git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.test"]
            subprocess.run([*git, "add", "."], check=True)
            subprocess.run([*git, "commit", "-q", "-m", "x"], check=True)
            (root / "src" / "a.py").write_text(swallowed + "\n\nVALUE = 1\n")
            self.assertIsNone(decide(_hook_input(root, ["src/a.py"])))

    def test_outside_a_repository_it_does_nothing(self):
        with fixture_repo({"src/a.py": LONG}) as root:
            self.assertIsNone(decide(_hook_input(root, ["src/a.py"])))


if __name__ == "__main__":
    unittest.main()
