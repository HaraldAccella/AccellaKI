"""CLI for ingesting approved department Markdown into Company Memory."""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

from .database import init_database, session_scope
from .departments import department_ids
from .embeddings import OllamaEmbeddingClient
from .markdown_ingest import iter_approved_markdown, statement_from_sections
from .repository import add_audit, upsert_parsed_markdown
from .settings import get_settings


@dataclass
class IngestSummary:
    scanned: int = 0
    imported: int = 0
    failed: dict[str, list[str]] = field(default_factory=dict)


def ingest_approved_memory(root: Path, departments: list[str] | None = None) -> IngestSummary:
    settings = get_settings()
    embedder = OllamaEmbeddingClient(settings)
    summary = IngestSummary()
    parsed_files = iter_approved_markdown(root, departments)
    summary.scanned = len(parsed_files)

    init_database()
    with session_scope() as session:
        for parsed in parsed_files:
            rel = str(parsed.path)
            if parsed.errors:
                summary.failed[rel] = parsed.errors
                continue
            statement = statement_from_sections(parsed.sections)
            if not statement:
                summary.failed[rel] = ["approved Markdown produced an empty memory statement"]
                continue
            embedding = embedder.embed(statement)
            memory, support_case = upsert_parsed_markdown(
                session,
                parsed=parsed,
                root=root,
                embedding=embedding,
            )
            summary.imported += 1
            add_audit(
                session,
                actor="markdown-ingestion",
                action="ingest_approved_markdown",
                resource_type="memory_item",
                resource_id=memory.id,
                payload={
                    "department": parsed.department,
                    "path": rel,
                    "support_case_id": support_case.id if support_case else None,
                },
            )
    return summary


def main(argv: Sequence[str] | None = None) -> int:
    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=settings.approved_knowledge_dir)
    parser.add_argument("--department", action="append", choices=department_ids())
    args = parser.parse_args(argv)

    summary = ingest_approved_memory(args.root, departments=args.department)
    print(f"Scanned: {summary.scanned}")
    print(f"Imported: {summary.imported}")
    if summary.failed:
        print("Failed:")
        for path, errors in summary.failed.items():
            print(f"- {path}")
            for error in errors:
                print(f"  - {error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
