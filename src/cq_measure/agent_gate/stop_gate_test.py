import io
import json
import subprocess
import unittest
from contextlib import redirect_stdout

from cq_measure.agent_gate.stop_gate import decide
from cq_measure.cli import main as measure_main
from cq_measure.testing import commit_all, fixture_repo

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
            commit_all(root)
            (root / "src" / "a.py").write_text(swallowed + "\n\nVALUE = 1\n")
            self.assertIsNone(decide(_hook_input(root, ["src/a.py"])))

    def test_a_function_whose_body_grew_too_complex_blocks(self):
        branches = "".join(f"    if kind == {number}:\n        total += {number}\n" for number in range(9))
        before = f"def price(kind, total):\n{branches}    return total\n"
        added = "".join(f"    if kind == {number}:\n        total += 1\n" for number in (20, 21, 22))
        with fixture_repo({"src/price.py": before}) as root:
            commit_all(root)
            (root / "src" / "price.py").write_text(f"def price(kind, total):\n{branches}{added}    return total\n")
            output = decide(_hook_input(root, ["src/price.py"]))
        self.assertIn("src/price.py:1  rule 4.3  complexity", output["reason"])

    def test_adding_code_to_a_junk_drawer_blocks(self):
        with fixture_repo({"src/billing/utils.py": "def total(values):\n    return sum(values)\n"}) as root:
            commit_all(root)
            path = root / "src" / "billing" / "utils.py"
            path.write_text(path.read_text() + "\n\ndef cents(value):\n    return round(value * 100)\n")
            output = decide(_hook_input(root, ["src/billing/utils.py"]))
            commit_all(root)
            path.write_text("def total(values):\n    return sum(values)\n")
            self.assertIsNone(decide(_hook_input(root, ["src/billing/utils.py"])))
        self.assertIn("src/billing/utils.py  rule 2.4  vague-name", output["reason"])
        self.assertIn("This turn added code to it.", output["reason"])

    def test_a_whole_file_finding_from_the_last_commit_does_not_block(self):
        with fixture_repo({"src/a.py": LONG}) as root:
            commit_all(root)
            (root / "src" / "a.py").write_text(LONG + "y = 2\n")
            self.assertIsNone(decide(_hook_input(root, ["src/a.py"])))

    def test_a_directory_that_was_full_and_got_a_file_blocks(self):
        files = {f"src/m{number}.py": "x = 1\n" for number in range(14)}
        with fixture_repo(files) as root:
            commit_all(root)
            (root / "src" / "m14.py").write_text("x = 1\n")
            output = decide(_hook_input(root, ["src/m14.py"]))
        self.assertIn("15 source files in `src`; warn above 12.", output["reason"])
        self.assertIn("At the last commit: 14.", output["reason"])

    def test_a_whole_file_finding_that_the_turn_caused_blocks(self):
        with fixture_repo({"src/a.py": "x = 1\n"}) as root:
            commit_all(root)
            (root / "src" / "a.py").write_text(LONG)
            output = decide(_hook_input(root, ["src/a.py"]))
        self.assertIn("src/a.py  rule 1.1  file-lines", output["reason"])

    def test_blocks_on_a_warn_and_on_the_directory_of_an_edited_file(self):
        files = {f"src/m{number}.py": "x = 1\n" for number in range(12)}
        with fixture_repo(files) as root:
            commit_all(root)
            (root / "src" / "m12.py").write_text("x = 1\n")
            output = decide(_hook_input(root, ["src/m12.py"]))
        self.assertIn("- src  rule 2.2  dir-files", output["reason"])

    def test_blocks_on_a_dependency_that_the_turn_added(self):
        before = '{"name": "a", "dependencies": {"left-pad": "1.0.0"}}\n'
        after = '{"name": "a", "dependencies": {"left-pad": "1.0.0", "moment": "2.0.0"}}\n'
        with fixture_repo({"package.json": before}) as root:
            commit_all(root)
            (root / "package.json").write_text(after)
            output = decide(_hook_input(root, ["package.json"]))
            config = json.dumps({"agent_gate": {"new_dependencies": False}})
            (root / ".code-quality.json").write_text(config)
            self.assertIsNone(decide(_hook_input(root, ["package.json"])))
        self.assertIn("package.json:1  rule 15.2  new-dependency: Adds the dependency `moment`", output["reason"])
        self.assertNotIn("left-pad", output["reason"])

    def test_outside_a_repository_it_does_nothing(self):
        with fixture_repo({"src/a.py": LONG}) as root:
            self.assertIsNone(decide(_hook_input(root, ["src/a.py"])))


if __name__ == "__main__":
    unittest.main()
