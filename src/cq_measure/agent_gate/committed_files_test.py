import unittest
from unittest import mock

from cq_measure.agent_gate.committed_files import (
    cache_key,
    head_commit,
    read_cache,
    typescript_package,
    write_cache,
    write_committed,
)
from cq_measure.agent_gate.head_findings import findings_at_head
from cq_measure.configuration import load_defaults
from cq_measure.reporting import Finding
from cq_measure.testing import commit_all, fixture_repo

LONG = "x = 1\n" * 501


class CommittedFilesTest(unittest.TestCase):
    def test_writes_the_committed_version_of_each_file(self):
        with fixture_repo({"src/a.py": "old = 1\n"}) as root, fixture_repo({}) as copy:
            self.assertIsNone(head_commit(root))
            commit_all(root)
            self.assertEqual(len(head_commit(root)), 40)
            (root / "src" / "a.py").write_text("new = 2\n")
            self.assertEqual(write_committed(root, ["src/a.py", "src/new.py"], copy), ["src/a.py"])
            self.assertEqual((copy / "src" / "a.py").read_text(), "old = 1\n")

    def test_the_cache_keeps_the_findings_of_one_key_by_check(self):
        finding = Finding("src", None, "2.2", "dir-files", "warn", "13 source files in `src`")
        with fixture_repo({"a.py": ""}) as root:
            commit_all(root)
            key = cache_key(head_commit(root), load_defaults())
            self.assertEqual(read_cache(root, key), {})
            write_cache(root, key, {"dir-files": [finding], "orphan-file": []})
            self.assertEqual(read_cache(root, key), {"dir-files": [finding], "orphan-file": []})
            self.assertEqual(read_cache(root, key + "-other"), {})
            self.assertTrue((root / ".git" / "cq-measure" / "head-findings.json").is_file())

    def test_a_second_measure_of_the_same_commit_uses_the_cache(self):
        files = {f"src/m{number}.py": "x = 1\n" for number in range(14)}
        with fixture_repo(files) as root:
            commit_all(root)
            first = findings_at_head(root, load_defaults(), ["src/m0.py"], {"dir-files"})
            with mock.patch("cq_measure.agent_gate.head_findings.extract_head", side_effect=AssertionError("not cached")):
                second = findings_at_head(root, load_defaults(), ["src/m0.py"], {"dir-files"})
                with self.assertRaises(AssertionError):
                    findings_at_head(root, load_defaults(), ["src/m0.py"], {"dir-files", "orphan-file"})
        self.assertEqual([finding.check for finding in first], ["dir-files"])
        self.assertEqual(first, second)

    def test_finds_the_typescript_package_nearest_to_an_edited_file(self):
        files = {"node_modules/typescript/package.json": "{}", "apps/web/node_modules/typescript/package.json": "{}"}
        with fixture_repo(files) as root:
            self.assertEqual(typescript_package(root, ["apps/web/src/a.ts"]), root / "apps/web/node_modules/typescript")
            self.assertEqual(typescript_package(root, ["lib/b.ts"]), root / "node_modules/typescript")
        with fixture_repo({"a.ts": ""}) as root:
            self.assertIsNone(typescript_package(root, ["a.ts"]))


if __name__ == "__main__":
    unittest.main()
