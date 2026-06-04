"""Approved Markdown ingestion for Company Memory."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import hashlib
from pathlib import Path
import re
from typing import Any

try:
    import yaml
except Exception:  # pragma: no cover - dependency installed by API setup
    yaml = None  # type: ignore[assignment]

from scripts.redaction import find_pii_findings

from .departments import DEPARTMENTS


REQUIRED_FIELDS = {
    "case_id_hash",
    "product_area",
    "language",
    "tags",
    "source_date",
    "review_status",
    "pii_checked",
}

CASE_SECTIONS = [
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

SECTION_RE = re.compile(r"^#{1,3}\s+(.+?)\s*$", re.MULTILINE)


@dataclass
class ParsedMarkdown:
    path: Path
    department: str
    frontmatter: dict[str, Any]
    sections: dict[str, str]
    text: str
    file_hash: str
    errors: list[str] = field(default_factory=list)

    @property
    def source_key(self) -> str:
        return hashlib.sha256(f"{self.department}:{self.file_hash}:{self.path.name}".encode("utf-8")).hexdigest()


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---", 4)
    if end == -1:
        return {}, text
    raw = text[4:end].strip()
    body = text[end + 4 :].lstrip()
    if yaml is None:
        fields: dict[str, Any] = {}
        for line in raw.splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                fields[key.strip()] = value.strip().strip('"')
        return fields, body
    data = yaml.safe_load(raw) or {}
    return data if isinstance(data, dict) else {}, body


def parse_sections(body: str) -> dict[str, str]:
    matches = list(SECTION_RE.finditer(body))
    sections: dict[str, str] = {}
    for index, match in enumerate(matches):
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(body)
        sections[match.group(1).strip()] = body[start:end].strip()
    return sections


def normalize_tags(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        cleaned = value.strip().strip("[]")
        if not cleaned:
            return []
        return [item.strip().strip('"').strip("'") for item in cleaned.split(",") if item.strip()]
    return []


def is_true(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "yes", "1"}


def validate_approved_document(frontmatter: dict[str, Any], sections: dict[str, str], text: str) -> list[str]:
    errors: list[str] = []
    for field_name in sorted(REQUIRED_FIELDS):
        if field_name not in frontmatter:
            errors.append(f"missing frontmatter field: {field_name}")
    if str(frontmatter.get("review_status", "")).strip().lower() != "approved":
        errors.append("review_status must be approved")
    if not is_true(frontmatter.get("pii_checked")):
        errors.append("pii_checked must be true")
    for section in CASE_SECTIONS:
        if section not in sections:
            errors.append(f"missing section: {section}")
    pii_findings = find_pii_findings(text)
    if pii_findings:
        errors.append("possible unredacted sensitive data: " + ", ".join(pii_findings))
    lowered = text.lower()
    if "raw transcript" in lowered or "conversation:" in lowered:
        errors.append("possible raw transcript marker found")
    return errors


def parse_approved_markdown(path: Path, department: str) -> ParsedMarkdown:
    text = path.read_text(encoding="utf-8")
    frontmatter, body = parse_frontmatter(text)
    sections = parse_sections(body)
    parsed = ParsedMarkdown(
        path=path,
        department=department,
        frontmatter=frontmatter,
        sections=sections,
        text=text,
        file_hash=file_hash(path),
    )
    parsed.errors = validate_approved_document(frontmatter, sections, text)
    return parsed


def iter_approved_markdown(root: Path, departments: list[str] | None = None) -> list[ParsedMarkdown]:
    selected = departments or list(DEPARTMENTS)
    parsed_files: list[ParsedMarkdown] = []
    for department in selected:
        if department not in DEPARTMENTS:
            raise ValueError(f"Unknown department: {department}")
        folder = root / department
        if not folder.exists():
            continue
        for path in sorted(folder.glob("*.md")):
            if path.name.lower() == "readme.md":
                continue
            parsed_files.append(parse_approved_markdown(path, department))
    return parsed_files


def statement_from_sections(sections: dict[str, str]) -> str:
    parts = []
    for name in ["Problem", "Symptoms", "Root Cause", "Resolution", "Verification", "Reusable Answer", "Caveats"]:
        value = sections.get(name, "").strip()
        if value:
            parts.append(f"{name}: {value}")
    return "\n\n".join(parts).strip()


def parsed_source_refs(parsed: ParsedMarkdown, root: Path) -> list[dict[str, Any]]:
    try:
        source_path = str(parsed.path.relative_to(root.parent.parent))
    except ValueError:
        source_path = str(parsed.path)
    return [
        {
            "type": "markdown",
            "path": source_path,
            "file_hash": parsed.file_hash,
            "case_id_hash": parsed.frontmatter.get("case_id_hash"),
            "source_date": str(parsed.frontmatter.get("source_date", "")),
        }
    ]


def parse_source_date(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(str(value), fmt)
        except ValueError:
            continue
    return None
