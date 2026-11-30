import unittest

from cq_measure.testing import findings_for


class TestNameTest(unittest.TestCase):
    def test_test_without_subject(self):
        found = findings_for({"src/helpers.test.ts": "", "src/a.ts": ""}, "test-name")
        self.assertEqual([f.path for f in found], ["src/helpers.test.ts"])

    def test_named_for_subject_or_package(self):
        files = {"src/a.ts": "", "src/a.test.ts": "", "src/billing/x.py": "", "src/test_billing.py": ""}
        self.assertEqual(findings_for(files, "test-name"), [])


    def test_integration_named_tests_need_no_subject(self):
        files = {
            "src/ledger/gl-lands.db.test.ts": "", "src/orders/orders_integration_test.py": "",
            "src/orders/test_checkout_e2e.py": "", "src/orders/ghost.test.ts": "",
        }
        self.assertEqual([f.path for f in findings_for(files, "test-name")], ["src/orders/ghost.test.ts"])

if __name__ == "__main__":
    unittest.main()
