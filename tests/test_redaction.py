import unittest

from scripts.redaction import find_pii_findings, redact_text


class RedactionTests(unittest.TestCase):
    def test_redacts_common_sensitive_values(self):
        text = (
            "Name: Ola Nordmann email ola@example.com phone +47 999 88 777 "
            "password=hunter2 ip 192.168.1.5 key ABCD-1234-EFGH-5678"
        )
        result = redact_text(text)

        self.assertIn("[REDACTED_CUSTOMER]", result.text)
        self.assertIn("[REDACTED_EMAIL]", result.text)
        self.assertIn("[REDACTED_PHONE]", result.text)
        self.assertIn("[REDACTED_IP]", result.text)
        self.assertIn("[REDACTED_SECRET]", result.text)
        self.assertEqual(find_pii_findings(result.text), [])

    def test_flags_unredacted_email(self):
        findings = find_pii_findings("Contact test@example.com")
        self.assertIn("email", findings)


if __name__ == "__main__":
    unittest.main()

