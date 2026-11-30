import json
import tempfile
import unittest
from pathlib import Path

from cq_measure.baseline.recorded_findings import BaselineError, fingerprint, read_baseline, write_baseline
from cq_measure.reporting import Finding

LONG = Finding("src/a.py", None, "1.1", "file-lines", "warn", "341 non-blank lines; warn above 300. Split it.")


class RecordedFindingsTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / ".code-quality-baseline.json"

    def test_fingerprint_drops_numbers_and_keeps_severity(self):
        self.assertEqual(fingerprint(LONG), "file-lines warn: # non-blank lines; warn above #. Split it.")

    def test_round_trip_counts_repeated_findings(self):
        write_baseline(self.path, [LONG, LONG])
        self.assertEqual(json.loads(self.path.read_text())["version"], 1)
        self.assertEqual(sum(read_baseline(self.path).values()), 2)

    def test_rejects_bad_json_and_other_versions(self):
        self.path.write_text("{")
        with self.assertRaisesRegex(BaselineError, "not valid JSON"):
            read_baseline(self.path)
        self.path.write_text('{"version": 9, "findings": {}}')
        with self.assertRaisesRegex(BaselineError, "--write-baseline"):
            read_baseline(self.path)


if __name__ == "__main__":
    unittest.main()
