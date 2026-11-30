import json
import tempfile
import unittest
from pathlib import Path

from cq_measure.agent_gate.turn_edits import files_edited_in_last_turn


def prompt(text):
    return {"type": "user", "message": {"content": text}}


def edit(tool, path, key="file_path", sidechain=False):
    block = {"type": "tool_use", "name": tool, "input": {key: path}}
    return {"type": "assistant", "isSidechain": sidechain, "message": {"content": [block]}}


RESULT = {"type": "user", "message": {"content": [{"type": "tool_result", "content": "ok"}]}}
META = {"type": "user", "isMeta": True, "message": {"content": "<system-reminder>"}}


class TurnEditsTest(unittest.TestCase):
    def transcript(self, entries, extra=""):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / "t.jsonl"
        path.write_text("\n".join(json.dumps(entry) for entry in entries) + "\n" + extra, encoding="utf-8")
        return path

    def test_only_edits_after_the_last_prompt_count(self):
        path = self.transcript([
            prompt("first"), edit("Write", "/r/old.py"), RESULT,
            prompt("second"), edit("Edit", "/r/a.py"), RESULT, META,
            edit("NotebookEdit", "/r/n.ipynb", key="notebook_path"), edit("Edit", "/r/a.py"),
        ])
        self.assertEqual(files_edited_in_last_turn(path), ["/r/a.py", "/r/n.ipynb"])

    def test_ignores_subagents_other_tools_and_bad_lines(self):
        path = self.transcript([prompt("go"), edit("Edit", "/r/sub.py", sidechain=True), edit("Read", "/r/x.py")], "not json\n")
        self.assertEqual(files_edited_in_last_turn(path), [])

    def test_missing_transcript_gives_no_paths(self):
        self.assertEqual(files_edited_in_last_turn(Path("/no/such/transcript.jsonl")), [])


if __name__ == "__main__":
    unittest.main()
