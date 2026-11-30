import unittest

from cq_measure.testing import findings_for

TS = """const a: any = 1;
const b = load() as any;
// @ts-ignore
call(b);
// eslint-disable-next-line @typescript-eslint/no-explicit-any
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- legacy payload
// eslint-disable-next-line camelcase
// eslint-disable-next-line no-console, no-alert
/* eslint-disable */
const ok: string = 'any';
"""

PY = """from typing import Any, cast


def public(value: Any) -> int:
    return cast(int, value)


def _private(value: Any):
    return value  # type: ignore


x = 1  # type: ignore[assignment]
"""


class TypeEscapeTest(unittest.TestCase):
    def test_typescript(self):
        found = findings_for({"a.ts": TS}, "type-escape")
        self.assertEqual([f.line for f in found], [1, 2, 3, 5, 9])

    def test_python(self):
        found = findings_for({"a.py": PY}, "type-escape")
        self.assertEqual([f.line for f in found], [4, 5, 9])

    def test_clean(self):
        self.assertEqual(findings_for({"a.ts": "const a: unknown = 1;\nconst many = 2;\n"}, "type-escape"), [])


    def test_args_and_kwargs_typed_any_are_not_escapes(self):
        text = "from typing import Any\n\ndef call(*args: Any, **kwargs: Any) -> None:\n    pass\n\ndef load(raw: Any) -> None:\n    pass\n"
        self.assertEqual([f.line for f in findings_for({"src/a.py": text}, "type-escape")], [6])

if __name__ == "__main__":
    unittest.main()
