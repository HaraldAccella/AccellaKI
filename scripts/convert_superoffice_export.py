"""Convert manually exported closed SuperOffice cases into draft Markdown notes."""

from __future__ import annotations

import argparse
import csv
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Any, Dict, Iterable, List, Sequence
from urllib import request

try:
    from .redaction import merge_counts, redact_text
except ImportError:  # pragma: no cover - supports direct script execution
    from redaction import merge_counts, redact_text


DEFAULT_SECTIONS = [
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

FIELD_ALIASES = {
    "case_id": ["case_id", "case id", "ticket_id", "ticket id", "id", "number", "saksnummer", "sak"],
    "status": ["status", "state", "case_status", "ticket_status", "resolved", "closed", "lukket", "ferdig"],
    "closed_at": ["closed_at", "closed", "closed date", "resolved_at", "resolved date", "lukket dato"],
    "date": ["date", "created_at", "created", "source_date", "created date", "dato"],
    "title": ["title", "subject", "headline", "emne", "overskrift"],
    "message": ["message", "body", "text", "comment", "chat", "transcript", "description", "melding"],
    "author": ["author", "sender", "from", "role", "speaker", "forfatter"],
    "product_area": ["product_area", "category", "queue", "department", "product", "produkt", "kategori"],
    "language": ["language", "lang", "sprak", "språk"],
}

CLOSED_WORDS = {"closed", "resolved", "done", "ferdig", "lukket", "lost", "solved", "avsluttet", "ja", "yes", "true", "1"}
OPEN_WORDS = {"open", "new", "pending", "active", "unresolved", "aapen", "åpen", "nei", "no", "false", "0"}


def normalized_row(row: Dict[str, Any]) -> Dict[str, Any]:
    return {str(key).strip().lower().replace("_", " "): value for key, value in row.items()}


def get_field(row: Dict[str, Any], canonical: str, default: str = "") -> str:
    normal = normalized_row(row)
    for alias in FIELD_ALIASES[canonical]:
        if alias in normal and normal[alias] not in (None, ""):
            return str(normal[alias]).strip()
    return default


def case_hash(case_id: str, source_name: str) -> str:
    raw = f"{source_name}|{case_id}".encode("utf-8", "replace")
    return hashlib.sha256(raw).hexdigest()[:16]


def safe_slug(value: str, fallback: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return slug[:60] or fallback


def detect_language(text: str) -> str:
    lower = text.lower()
    norwegian_hits = sum(lower.count(word) for word in [" og ", " ikke ", " med ", " det ", " kunde ", " feil ", " løst ", "årsak "])
    return "no" if norwegian_hits >= 2 or any(ch in lower for ch in "æøå") else "en"


def is_closed(case: Dict[str, Any], assume_closed: bool) -> bool:
    status = str(case.get("status") or "").strip().lower()
    closed_at = str(case.get("closed_at") or "").strip()
    if closed_at:
        return True
    if status:
        if status in CLOSED_WORDS or any(word in status for word in CLOSED_WORDS):
            return True
        if status in OPEN_WORDS or any(word in status for word in OPEN_WORDS):
            return False
    return assume_closed


def trim(text: str, limit: int = 700) -> str:
    compact = re.sub(r"\s+", " ", text).strip()
    if len(compact) <= limit:
        return compact
    return compact[: limit - 3].rstrip() + "..."


def extract_resolution(messages: Sequence[Dict[str, str]]) -> str:
    joined = "\n".join(message.get("text", "") for message in messages)
    candidates = []
    for line in joined.splitlines():
        lower = line.lower()
        if any(word in lower for word in ["resolved", "solution", "fixed", "root cause", "løst", "løsning", "rettet", "årsak"]):
            candidates.append(line.strip())
    if candidates:
        return trim(" ".join(candidates), 900)
    if messages:
        return trim(messages[-1].get("text", ""), 900)
    return "Unknown. Human reviewer must complete this section."


def extract_problem(title: str, messages: Sequence[Dict[str, str]]) -> str:
    first_customer = ""
    for message in messages:
        role = message.get("role", "").lower()
        if role in {"customer", "user", "client", "kunde"} or not first_customer:
            first_customer = message.get("text", "")
            if role in {"customer", "user", "client", "kunde"}:
                break
    if title and first_customer:
        return trim(f"{title}. {first_customer}", 900)
    return trim(title or first_customer or "Unknown. Human reviewer must complete this section.", 900)


def render_yaml(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return "[" + ", ".join(json.dumps(str(item), ensure_ascii=False) for item in value) + "]"
    return json.dumps(str(value), ensure_ascii=False)


def call_ollama_summary(model: str, redacted_context: str) -> str | None:
    prompt = (
        "Create a concise internal support knowledge note from this redacted closed support case. "
        "Do not add facts that are not present. Keep it reusable and anonymized. "
        "Use exactly these Markdown headings: Problem, Environment, Symptoms, Root Cause, "
        "Resolution, Verification, Reusable Answer, Escalation Notes, Caveats.\n\n"
        f"{redacted_context[:12000]}"
    )
    payload = json.dumps({"model": model, "prompt": prompt, "stream": False}, ensure_ascii=False).encode("utf-8")
    req = request.Request("http://localhost:11434/api/generate", data=payload, headers={"Content-Type": "application/json"})
    try:
        with request.urlopen(req, timeout=120) as response:
            data = json.loads(response.read().decode("utf-8"))
            return data.get("response")
    except Exception:
        return None


def ensure_sections(markdown: str) -> str:
    output = markdown.strip()
    for section in DEFAULT_SECTIONS:
        if not re.search(rf"^#\s+{re.escape(section)}\s*$", output, flags=re.MULTILINE):
            output += f"\n\n# {section}\n\nUnknown. Human reviewer must complete this section.\n"
    return output.strip() + "\n"


def build_note(case: Dict[str, Any], source_name: str, use_ollama: bool, model: str) -> tuple[str, Dict[str, int]]:
    messages = case.get("messages", [])
    redacted_results = [redact_text(message.get("text", "")) for message in messages]
    redacted_messages = [
        {"role": message.get("role", "unknown"), "text": result.text}
        for message, result in zip(messages, redacted_results)
    ]
    counts = merge_counts(redacted_results)

    title_result = redact_text(case.get("title", ""))
    title = title_result.text
    for key, value in title_result.counts.items():
        counts[key] = counts.get(key, 0) + value

    joined = "\n".join(f"{message['role']}: {message['text']}" for message in redacted_messages)
    product_area = redact_text(case.get("product_area", "unknown")).text or "unknown"
    language = case.get("language") or detect_language(f"{title}\n{joined}")
    source_date = case.get("date") or case.get("closed_at") or date.today().isoformat()
    case_id = str(case.get("case_id") or source_name)
    note_id = case_hash(case_id, source_name)

    frontmatter = {
        "case_id_hash": note_id,
        "product_area": product_area,
        "language": language,
        "tags": [safe_slug(product_area, "unknown")],
        "source_date": source_date[:10],
        "review_status": "draft",
        "pii_checked": False,
    }

    generated_body = None
    if use_ollama:
        generated_body = call_ollama_summary(model, f"Title: {title}\n\nConversation:\n{joined}")

    if generated_body:
        body = ensure_sections(generated_body)
    else:
        problem = extract_problem(title, redacted_messages)
        resolution = extract_resolution(redacted_messages)
        body = f"""# Problem

{problem}

# Environment

Product area: {product_area}. Human reviewer should add version, module, and operating environment if known.

# Symptoms

{trim(joined, 900) if joined else "Unknown. Human reviewer must complete this section."}

# Root Cause

Unknown. Human reviewer must complete this section from the closed case.

# Resolution

{resolution}

# Verification

Unknown. Human reviewer must add how the resolution was verified.

# Reusable Answer

Use the resolution above as a draft only after checking that the current case has the same symptoms and environment.

# Escalation Notes

Escalate if the symptoms, version, customer environment, or error messages differ from this note.

# Caveats

Generated draft from a redacted closed case. Human review is required before indexing.
"""
        body = ensure_sections(body)

    yaml = "---\n" + "\n".join(f"{key}: {render_yaml(value)}" for key, value in frontmatter.items()) + "\n---\n\n"
    return yaml + body, counts


def normalize_message(raw: Any) -> Dict[str, str]:
    if isinstance(raw, dict):
        role = get_field(raw, "author", "unknown")
        text = get_field(raw, "message", "")
        if not text:
            text = " ".join(str(value) for value in raw.values() if isinstance(value, (str, int, float)))
        return {"role": role or "unknown", "text": text}
    return {"role": "unknown", "text": str(raw)}


def normalize_case(raw: Dict[str, Any], source_name: str) -> Dict[str, Any]:
    messages: List[Dict[str, str]] = []
    for key in ["messages", "conversation", "comments", "chats", "chat", "entries", "items"]:
        value = raw.get(key)
        if isinstance(value, list):
            messages.extend(normalize_message(item) for item in value)
        elif isinstance(value, str):
            messages.append({"role": "unknown", "text": value})
    if not messages:
        message = get_field(raw, "message", "")
        if message:
            messages.append({"role": get_field(raw, "author", "unknown"), "text": message})

    return {
        "case_id": get_field(raw, "case_id", source_name),
        "status": get_field(raw, "status", ""),
        "closed_at": get_field(raw, "closed_at", ""),
        "date": get_field(raw, "date", ""),
        "title": get_field(raw, "title", ""),
        "product_area": get_field(raw, "product_area", "unknown"),
        "language": get_field(raw, "language", ""),
        "messages": messages,
    }


def read_json_cases(path: Path) -> List[Dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if isinstance(data, dict):
        for key in ["cases", "tickets", "results", "data", "items"]:
            if isinstance(data.get(key), list):
                data = data[key]
                break
    if isinstance(data, list):
        return [normalize_case(item, path.stem) for item in data if isinstance(item, dict)]
    if isinstance(data, dict):
        return [normalize_case(data, path.stem)]
    return []


def read_csv_cases(path: Path) -> List[Dict[str, Any]]:
    grouped: Dict[str, Dict[str, Any]] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for index, row in enumerate(reader, start=1):
            normalized = normalize_case(row, f"{path.stem}-{index}")
            case_id = normalized["case_id"] or f"{path.stem}-{index}"
            if case_id not in grouped:
                grouped[case_id] = normalized
            else:
                grouped[case_id]["messages"].extend(normalized["messages"])
                for key in ["status", "closed_at", "date", "title", "product_area", "language"]:
                    if not grouped[case_id].get(key) and normalized.get(key):
                        grouped[case_id][key] = normalized[key]
    return list(grouped.values())


def read_text_case(path: Path) -> List[Dict[str, Any]]:
    text = path.read_text(encoding="utf-8-sig")
    return [
        {
            "case_id": path.stem,
            "status": "",
            "closed_at": "",
            "date": "",
            "title": path.stem.replace("-", " ").replace("_", " "),
            "product_area": "unknown",
            "language": detect_language(text),
            "messages": [{"role": "unknown", "text": text}],
        }
    ]


def iter_input_files(input_path: Path) -> Iterable[Path]:
    if input_path.is_file():
        yield input_path
        return
    for extension in ("*.json", "*.csv", "*.txt", "*.md"):
        yield from sorted(input_path.rglob(extension))


def read_cases(path: Path) -> List[Dict[str, Any]]:
    suffix = path.suffix.lower()
    if suffix == ".json":
        return read_json_cases(path)
    if suffix == ".csv":
        return read_csv_cases(path)
    if suffix in {".txt", ".md"}:
        return read_text_case(path)
    return []


def write_case_note(note: str, output_dir: Path, case: Dict[str, Any], source_name: str) -> Path:
    note_hash = case_hash(str(case.get("case_id") or source_name), source_name)
    product = safe_slug(str(case.get("product_area") or "unknown"), "unknown")
    filename = f"{note_hash}_{product}.md"
    target = output_dir / filename
    target.write_text(note, encoding="utf-8")
    return target


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Raw export file or directory")
    parser.add_argument("--output", type=Path, default=Path("memory/draft_case_notes"))
    parser.add_argument("--assume-closed", action="store_true", help="Allow cases without status/closed date")
    parser.add_argument("--use-ollama", action="store_true", help="Ask local Ollama to summarize redacted cases")
    parser.add_argument("--model", default="qwen3:8b", help="Ollama model for optional summarization")
    args = parser.parse_args(argv)

    args.output.mkdir(parents=True, exist_ok=True)
    written = 0
    skipped = 0
    totals: Dict[str, int] = {}

    for file_path in iter_input_files(args.input):
        try:
            cases = read_cases(file_path)
        except Exception as exc:
            print(f"SKIP {file_path}: {exc}", file=sys.stderr)
            skipped += 1
            continue
        for case in cases:
            if not is_closed(case, assume_closed=args.assume_closed):
                skipped += 1
                continue
            note, counts = build_note(case, file_path.name, args.use_ollama, args.model)
            target = write_case_note(note, args.output, case, file_path.name)
            written += 1
            for key, value in counts.items():
                totals[key] = totals.get(key, 0) + value
            print(f"WROTE {target}")

    print(f"Done. written={written} skipped={skipped} redactions={json.dumps(totals, sort_keys=True)}")
    return 0 if written or skipped else 1


if __name__ == "__main__":
    raise SystemExit(main())
