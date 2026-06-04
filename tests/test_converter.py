import tempfile
import unittest
from pathlib import Path

from scripts.convert_superoffice_export import main
from scripts.validate_knowledge import validate_file


ROOT = Path(__file__).resolve().parent


class ConverterTests(unittest.TestCase):
    def test_csv_conversion_skips_open_cases_and_generates_draft(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            code = main([
                str(ROOT / "fixtures" / "sample_superoffice_export.csv"),
                "--output",
                str(output),
            ])

            self.assertEqual(code, 0)
            files = list(output.glob("*.md"))
            self.assertEqual(len(files), 1)
            text = files[0].read_text(encoding="utf-8")
            self.assertIn("review_status: \"draft\"", text)
            self.assertIn("[REDACTED_EMAIL]", text)
            self.assertNotIn("Unresolved sync issue", text)

            errors = validate_file(files[0], require_approved=False)
            self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()

