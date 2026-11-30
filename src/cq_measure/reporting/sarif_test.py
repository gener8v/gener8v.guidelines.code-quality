import json
import unittest

from cq_measure.reporting.findings import Finding
from cq_measure.reporting.sarif import render_sarif

CHECKS = {"file-lines": {"rule": "1.1", "warn": 300, "fail": 500}, "debug-output": {"rule": "18.4", "severity": "warn"}}
RULES = {"1.1": {"title": "Keep each source file short", "url": "https://example.test/01-files.md#11"}}
FINDINGS = [
    Finding("src/a.py", None, "1.1", "file-lines", "fail", "612 non-blank lines; fail above 500. Split it."),
    Finding("src/b.py", 7, "18.4", "debug-output", "warn", "`print` call."),
]


class SarifTest(unittest.TestCase):
    def setUp(self):
        self.run = json.loads(render_sarif(FINDINGS, CHECKS, RULES, "0.2.0"))["runs"][0]

    def test_rules_carry_the_rule_title_and_link(self):
        rules = {rule["id"]: rule for rule in self.run["tool"]["driver"]["rules"]}
        self.assertEqual(rules["file-lines"]["shortDescription"]["text"], "Rule 1.1: Keep each source file short")
        self.assertEqual(rules["file-lines"]["helpUri"], "https://example.test/01-files.md#11")
        self.assertEqual(rules["debug-output"]["defaultConfiguration"], {"level": "warning"})

    def test_results_map_severity_location_and_rule_index(self):
        first, second = self.run["results"]
        self.assertEqual(first["level"], "error")
        self.assertNotIn("region", first["locations"][0]["physicalLocation"])
        self.assertEqual(second["locations"][0]["physicalLocation"]["region"], {"startLine": 7})
        rules = self.run["tool"]["driver"]["rules"]
        self.assertEqual(rules[second["ruleIndex"]]["id"], "debug-output")

    def test_fingerprint_ignores_the_line(self):
        moved = Finding("src/b.py", 90, "18.4", "debug-output", "warn", "`print` call.")
        again = json.loads(render_sarif([moved], CHECKS, RULES, "0.2.0"))["runs"][0]["results"][0]
        self.assertEqual(again["partialFingerprints"], self.run["results"][1]["partialFingerprints"])


if __name__ == "__main__":
    unittest.main()
