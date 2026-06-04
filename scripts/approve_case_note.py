"""Copy a reviewed draft note into approved_knowledge."""

from __future__ import annotations

import argparse
from pathlib import Path
import re
from typing import Sequence

try:
    from .validate_knowledge import validate_file
except ImportError:  # pragma: no cover - supports direct script execution
    from validate_knowledge import validate_file


def replace_frontmatter_value(text: str, key: str, value: str) -> str:
    pattern = re.compile(rf"^({re.escape(key)}:\s*).*$", re.MULTILINE)
    if pattern.search(text):
        return pattern.sub(rf"\g<1>{value}", text, count=1)
    if text.startswith("---\n"):
        return text.replace("---\n", f"---\n{key}: {value}\n", 1)
    return f"---\n{key}: {value}\n---\n\n{text}"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("draft", type=Path)
    parser.add_argument("--output", type=Path, default=Path("memory/approved_knowledge"))
    parser.add_argument("--pii-checked", action="store_true", help="Confirm a human PII review has been completed")
    args = parser.parse_args(argv)

    if not args.pii_checked:
        print("Refusing to approve without --pii-checked.")
        return 1

    text = args.draft.read_text(encoding="utf-8")
    text = replace_frontmatter_value(text, "review_status", '"approved"')
    text = replace_frontmatter_value(text, "pii_checked", "true")

    args.output.mkdir(parents=True, exist_ok=True)
    target = args.output / args.draft.name
    target.write_text(text, encoding="utf-8")

    errors = validate_file(target, require_approved=True)
    if errors:
        target.unlink(missing_ok=True)
        print("Approval failed validation:")
        for error in errors:
            print(f"  - {error}")
        return 1

    print(f"Approved {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
