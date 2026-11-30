import unittest

from cq_measure.behavior.secret_literal import mask
from cq_measure.testing import findings_for

AWS = "AKIA" + "Q3EXAMPLF7ZZTOPQ"
GITHUB = "ghp_" + "a1B2" * 9
PEM = "-----BEGIN " + "RSA PRIVATE KEY-----"
PEM_BODY = "MIIEowIBAAKCAQEAu1SU1LfVLPHCozMxH2Mo4lgOEePzNm0tRgeLezV6ffAt0gun" * 3 + "\n"
OPENAI = "sk-" + "proj-" + "Ab3dE6gH9jK2mN5pQ8sT1v"


class SecretLiteralTest(unittest.TestCase):
    def test_token_formats_are_masked(self):
        text = f'aws = "{AWS}"\ngh = "{GITHUB}"\n{PEM}\n{PEM_BODY}key = "{OPENAI}"\n'
        found = findings_for({"config.py": text}, "secret-literal")
        self.assertEqual([f.line for f in found], [1, 2, 3, 5])
        self.assertTrue(all(f.severity == "fail" for f in found))
        self.assertNotIn(AWS, found[0].message)
        self.assertIn("AKIA****", found[0].message)

    def test_assignments_outside_tests(self):
        text = 'DB_PASSWORD = "hunter2Hunter"\napi_key: "zX9qLm22pQ"\n'
        self.assertEqual([f.line for f in findings_for({"settings.py": text}, "secret-literal")], [1, 2])
        self.assertEqual(findings_for({"settings_test.py": text}, "secret-literal"), [])

    def test_placeholders_and_names(self):
        text = (
            'password = "changeme123"\ntoken_url = "https://x.io/token"\nsecret = "${SECRET}"\n'
            'tokenType = "access_token"\naws = "AKIAIOSFODNN7EXAMPLE"\nkey = "sk-short"\n'
            'slack = "xoxb-123456789012-abcdefghijkl"\n'
        )
        self.assertEqual(findings_for({"settings.py": text}, "secret-literal"), [])
        self.assertEqual(mask("abcdefgh"), "abcd****")

    def test_identifiers_and_env_references_are_not_values(self):
        text = 'secret_key = "env(SECRET_VALUE)"\nsecret = "appRoleAssignmentRequired"\nDEFAULT_TIKTOKEN_ENCODING = "cl100k_base"\n'
        self.assertEqual(findings_for({"settings.py": text}, "secret-literal"), [])

    def test_real_looking_keys_are_still_found(self):
        text = 'stripe_secret = "' + "sk_live_" + '51HxQ7aZk9LmPw3vB"\naws = "' + AWS + '"\n'
        self.assertEqual([f.line for f in findings_for({"pay.ts": text}, "secret-literal")], [1, 2])

    def test_a_commented_out_secret_is_still_a_secret(self):
        text = '# secret_key = "env(SECRET_VALUE)"\n# password = "hunter2Hunter"\n'
        self.assertEqual([f.line for f in findings_for({"settings.py": text}, "secret-literal")], [2])

    def test_a_letters_only_password_is_a_secret(self):
        text = 'password = "CorrectHorseBattery"\n'
        self.assertEqual([f.line for f in findings_for({"settings.py": text}, "secret-literal")], [1])

    def test_pem_needs_a_body(self):
        self.assertEqual(findings_for({"notes.md": PEM + "\n"}, "secret-literal"), [])
        self.assertEqual(findings_for({"check.py": f'HEADER = "{PEM}"\n'}, "secret-literal"), [])

    def test_real_tokens_in_test_files_are_found(self):
        self.assertEqual(len(findings_for({"config_test.py": f'aws = "{AWS}"\n'}, "secret-literal")), 1)


if __name__ == "__main__":
    unittest.main()
