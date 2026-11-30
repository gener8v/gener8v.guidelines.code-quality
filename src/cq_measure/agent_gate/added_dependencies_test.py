import unittest

from cq_measure.agent_gate.added_dependencies import added_dependencies, tomllib
from cq_measure.testing import commit_all, fixture_repo


class AddedDependenciesTest(unittest.TestCase):
    def _added(self, path, before, after):
        with fixture_repo({path: before}) as root:
            commit_all(root)
            (root / path).write_text(after, encoding="utf-8")
            return [(finding.line, finding.message.split("`")[1]) for finding in added_dependencies(root, [path])]

    def test_requirements(self):
        before = "requests==2.0\n-r base.txt\n"
        after = "requests==2.1\n-r base.txt\n# a comment\nDate_Parser[x]>=1 ; python_version > '3'\n"
        self.assertEqual(self._added("requirements-dev.txt", before, after), [(4, "date-parser")])

    def test_go_mod(self):
        before = "module example.test/a\n\ngo 1.22\n\nrequire (\n\tgithub.com/a/one v1.0.0\n)\n"
        after = (
            "module example.test/a\n\ngo 1.22\n\nrequire (\n\tgithub.com/a/one v1.0.0\n\tgithub.com/b/two v0.1.0\n"
            "\tgithub.com/c/three v0.1.0 // indirect\n)\n\nrequire github.com/d/four v2.0.0\n\n"
            "replace github.com/a/one => ../one\n"
        )
        self.assertEqual(self._added("go.mod", before, after), [(7, "github.com/b/two"), (11, "github.com/d/four")])

    @unittest.skipIf(tomllib is None, "TOML needs Python 3.11")
    def test_pyproject_and_cargo(self):
        before = '[project]\nname = "a"\ndependencies = []\n'
        after = '[project]\nname = "a"\ndependencies = ["dateparser>=1"]\n\n[dependency-groups]\ndev = ["pytest"]\n'
        self.assertEqual(self._added("pyproject.toml", before, after), [(3, "dateparser"), (6, "pytest")])
        cargo = '[package]\nname = "a"\n\n[dependencies]\nserde = "1"\n'
        self.assertEqual(self._added("Cargo.toml", cargo, cargo + 'regex = "1"\n'), [(6, "regex")])

    def test_a_new_manifest_and_a_broken_one_add_nothing(self):
        with fixture_repo({"README.md": "a\n"}) as root:
            commit_all(root)
            (root / "package.json").write_text('{"dependencies": {"moment": "2"}}', encoding="utf-8")
            self.assertEqual(added_dependencies(root, ["package.json"]), [])
        self.assertEqual(self._added("package.json", '{"dependencies": {}}', "{ not json"), [])


if __name__ == "__main__":
    unittest.main()
