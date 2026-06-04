"""Repository helpers for memory search and mutation."""

from __future__ import annotations

import math
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from .markdown_ingest import (
    ParsedMarkdown,
    normalize_tags,
    parsed_source_refs,
    parse_source_date,
    statement_from_sections,
)
from .models import AuditLog, MemoryFlag, MemoryItem, SupportCase
from .settings import Settings


def cosine_similarity(left: list[float] | None, right: list[float] | None) -> float:
    if not left or not right:
        return 0.0
    size = min(len(left), len(right))
    dot = sum(left[i] * right[i] for i in range(size))
    left_norm = math.sqrt(sum(left[i] * left[i] for i in range(size)))
    right_norm = math.sqrt(sum(right[i] * right[i] for i in range(size)))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return dot / (left_norm * right_norm)


def add_audit(
    session: Session,
    *,
    actor: str,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    payload: dict[str, Any] | None = None,
) -> None:
    session.add(
        AuditLog(
            actor=actor,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            payload=payload or {},
        )
    )


def upsert_parsed_markdown(
    session: Session,
    *,
    parsed: ParsedMarkdown,
    root,
    embedding: list[float],
) -> tuple[MemoryItem, SupportCase | None]:
    source_refs = parsed_source_refs(parsed, root)
    statement = statement_from_sections(parsed.sections)
    tags = normalize_tags(parsed.frontmatter.get("tags"))

    memory = session.scalar(select(MemoryItem).where(MemoryItem.source_key == parsed.source_key))
    if memory is None:
        memory = MemoryItem(source_key=parsed.source_key, department=parsed.department, statement=statement)
        session.add(memory)

    memory.department = parsed.department
    memory.memory_type = "case_resolution"
    memory.statement = statement
    memory.status = "approved"
    memory.visibility = "department"
    memory.confidence = 0.85
    memory.tags = tags
    memory.source_refs = source_refs
    memory.approved_by = "markdown-ingestion"
    memory.valid_from = parse_source_date(parsed.frontmatter.get("source_date"))
    memory.embedding = embedding

    support_case = None
    case_id_hash = str(parsed.frontmatter.get("case_id_hash", "")).strip()
    if case_id_hash:
        support_case = session.scalar(select(SupportCase).where(SupportCase.source_key == parsed.source_key))
        if support_case is None:
            support_case = SupportCase(
                source_key=parsed.source_key,
                department=parsed.department,
                case_id_hash=case_id_hash,
            )
            session.add(support_case)
        support_case.department = parsed.department
        support_case.case_id_hash = case_id_hash
        support_case.product_area = str(parsed.frontmatter.get("product_area", "")).strip() or None
        support_case.environment = parsed.sections.get("Environment")
        support_case.symptoms = parsed.sections.get("Symptoms")
        support_case.root_cause = parsed.sections.get("Root Cause")
        support_case.resolution = parsed.sections.get("Resolution")
        support_case.verification = parsed.sections.get("Verification")
        support_case.status = "resolved"
        support_case.source_refs = source_refs
        support_case.resolved_at = parse_source_date(parsed.frontmatter.get("source_date"))
        support_case.embedding = embedding

    return memory, support_case


def search_memory(
    session: Session,
    *,
    settings: Settings,
    department: str,
    query_embedding: list[float],
    tags: list[str] | None,
    limit: int,
) -> list[tuple[MemoryItem, float]]:
    rows = list(
        session.scalars(
            select(MemoryItem)
            .where(MemoryItem.department == department)
            .where(MemoryItem.status == "approved")
            .limit(settings.max_search_rows)
        )
    )
    if tags:
        tag_set = set(tags)
        rows = [row for row in rows if tag_set.intersection(set(row.tags or []))]
    scored = [(row, cosine_similarity(row.embedding, query_embedding)) for row in rows]
    scored.sort(key=lambda item: item[1], reverse=True)
    return scored[:limit]


def search_cases(
    session: Session,
    *,
    settings: Settings,
    department: str,
    query_embedding: list[float],
    product_area: str | None,
    limit: int,
) -> list[tuple[SupportCase, float]]:
    query = select(SupportCase).where(SupportCase.department == department).where(SupportCase.status == "resolved")
    if product_area:
        query = query.where(SupportCase.product_area == product_area)
    rows = list(session.scalars(query.limit(settings.max_search_rows)))
    scored = [(row, cosine_similarity(row.embedding, query_embedding)) for row in rows]
    scored.sort(key=lambda item: item[1], reverse=True)
    return scored[:limit]


def create_flag(
    session: Session,
    *,
    memory_id: str,
    reason: str,
    details: str | None,
    actor: str,
) -> MemoryFlag:
    flag = MemoryFlag(memory_id=memory_id, reason=reason, details=details, created_by=actor)
    session.add(flag)
    add_audit(
        session,
        actor=actor,
        action="flag_memory",
        resource_type="memory_item",
        resource_id=memory_id,
        payload={"reason": reason, "details": details},
    )
    return flag
