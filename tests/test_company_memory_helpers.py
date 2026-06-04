import tempfile
import unittest
from pathlib import Path

from company_memory_api.departments import DEPARTMENTS, get_department
from company_memory_api.markdown_ingest import (
    iter_approved_markdown,
    normalize_tags,
    parse_frontmatter,
    parse_sections,
    validate_approved_document,
)


APPROVED_NOTE = """---
case_id_hash: "abc123"
product_area: "Portal"
language: "nb"
tags: ["sync", "portal"]
source_date: "2026-01-15"
review_status: "approved"
pii_checked: true
---

# Problem
Portal sync fails.

# Environment
Windows client.

# Symptoms
Sync error appears.

# Root Cause
Old cached token.

# Resolution
Clear the cache and sign in again.

# Verification
Sync completes.

# Reusable Answer
Ask the user to clear cache and retry sign-in.

# Escalation Notes
Escalate if cache clearing does not help.

# Caveats
Do not request credentials.
"""


class CompanyMemoryHelperTests(unittest.TestCase):
    def test_departments_include_expected_v1_ids(self):
        self.assertEqual(
            set(DEPARTMENTS),
            {"service", "process", "legal", "product-management", "product-development", "sales"},
        )
        self.assertEqual(get_department("sales").group_name, "ai-sales")

    def test_markdown_parser_accepts_approved_case_note(self):
        frontmatter, body = parse_frontmatter(APPROVED_NOTE)
        sections = parse_sections(body)

        self.assertEqual(frontmatter["review_status"], "approved")
        self.assertIn("Resolution", sections)
        self.assertEqual(validate_approved_document(frontmatter, sections, APPROVED_NOTE), [])
        self.assertEqual(normalize_tags(frontmatter["tags"]), ["sync", "portal"])

    def test_iter_approved_markdown_is_department_scoped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            service_dir = root / "service"
            raw_dir = root.parent / "raw_exports"
            service_dir.mkdir()
            raw_dir.mkdir(exist_ok=True)
            (service_dir / "approved.md").write_text(APPROVED_NOTE, encoding="utf-8")
            (raw_dir / "raw.md").write_text("raw transcript", encoding="utf-8")

            parsed = iter_approved_markdown(root, departments=["service"])

        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0].department, "service")
        self.assertEqual(parsed[0].errors, [])


if __name__ == "__main__":
    unittest.main()
