"""Validate approved Markdown knowledge files before indexing."""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys
from typing import Dict, List, Sequence

try:
    from .redaction import find_pii_findings
except ImportError:  # pragma: no cover - supports direct script execution
    from redaction import find_pii_findings


REQUIRED_FIELDS = [
    "case_id_hash",
    "product_area",
    "language",
    "tags",
    "source_date",
    "review_status",
    "pii_checked",
]

REQUIRED_SECTIONS = [
    "Problem",
    "Environment",
    "Symptoms",
    "Root Cause",
    "Resolution",
    "Verification",
    "Reusable Answer",
    "Escalation Notes",
    "Caveats",
]


def parse_frontmatter(text: str) -> tuple[Dict[str, str], str]:
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---", 4)
    if end == -1:
        return {}, text
    raw = text[4:end]
    body = text[end + 4 :]
    fields: Dict[str, str] = {}
    for line in raw.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        fields[key.strip()] = value.strip().strip('"')
    return fields, body


def validate_file(path: Path, require_approved: bool) -> List[str]:
    errors: List[str] = []
    text = path.read_text(encoding="utf-8")
    frontmatter, body = parse_frontmatter(text)

    for field in REQUIRED_FIELDS:
        if field not in frontmatter:
            errors.append(f"missing frontmatter field: {field}")

    if require_approved and frontmatter.get("review_status") != "approved":
        errors.append("review_status must be approved")
    if require_approved and frontmatter.get("pii_checked", "").lower() != "true":
        errors.append("pii_checked must be true")

    for section in REQUIRED_SECTIONS:
        if not re.search(rf"^#\s+{re.escape(section)}\s*$", body, flags=re.MULTILINE):
            errors.append(f"missing section: {section}")

    findings = find_pii_findings(text)
    if findings:
        errors.append("possible unredacted sensitive data: " + ", ".join(findings))

    if "raw transcript" in body.lower() or "conversation:" in body.lower():
        errors.append("possible raw transcript marker found")

    return errors


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, nargs="?", default=Path("memory/approved_knowledge"))
    parser.add_argument("--allow-draft", action="store_true", help="Validate draft files without requiring approval fields")
    args = parser.parse_args(argv)

    files = [args.path] if args.path.is_file() else sorted(args.path.rglob("*.md"))
    files = [path for path in files if path.name.lower() != "readme.md"]

    failed = 0
    for file_path in files:
        errors = validate_file(file_path, require_approved=not args.allow_draft)
        if errors:
            failed += 1
            print(f"FAIL {file_path}")
            for error in errors:
                print(f"  - {error}")
        else:
            print(f"OK {file_path}")

    if not files:
        print(f"No Markdown files found under {args.path}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
