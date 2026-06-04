"""SQLAlchemy models for approved company memory."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
import uuid

from sqlalchemy import DateTime, Float, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import JSON

try:
    from pgvector.sqlalchemy import Vector
except Exception:  # pragma: no cover - exercised only when pgvector is unavailable
    Vector = None  # type: ignore[assignment]


JsonType = JSONB().with_variant(JSON(), "sqlite")


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def uuid_str() -> str:
    return str(uuid.uuid4())


def embedding_column(dimensions: int):
    if Vector is None:
        return mapped_column(JSON, nullable=True)
    return mapped_column(Vector(dimensions), nullable=True)


class Base(DeclarativeBase):
    pass


class MemoryItem(Base):
    __tablename__ = "memory_items"
    __table_args__ = (UniqueConstraint("source_key", name="uq_memory_items_source_key"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    source_key: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    department: Mapped[str] = mapped_column(String(64), index=True)
    memory_type: Mapped[str] = mapped_column(String(64), default="knowledge_note", index=True)
    statement: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(32), default="candidate", index=True)
    visibility: Mapped[str] = mapped_column(String(32), default="department", index=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.7)
    tags: Mapped[list[str]] = mapped_column(JsonType, default=list)
    source_refs: Mapped[list[dict[str, Any]]] = mapped_column(JsonType, default=list)
    approved_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    valid_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    valid_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    superseded_by: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, onupdate=now_utc)
    embedding = embedding_column(768)


class SupportCase(Base):
    __tablename__ = "support_cases"
    __table_args__ = (UniqueConstraint("source_key", name="uq_support_cases_source_key"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    source_key: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    case_id_hash: Mapped[str] = mapped_column(String(128), index=True)
    department: Mapped[str] = mapped_column(String(64), index=True)
    product_area: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    environment: Mapped[str | None] = mapped_column(Text, nullable=True)
    symptoms: Mapped[str | None] = mapped_column(Text, nullable=True)
    root_cause: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolution: Mapped[str | None] = mapped_column(Text, nullable=True)
    verification: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="resolved", index=True)
    source_refs: Mapped[list[dict[str, Any]]] = mapped_column(JsonType, default=list)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, onupdate=now_utc)
    embedding = embedding_column(768)


class MemoryFlag(Base):
    __tablename__ = "memory_flags"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    memory_id: Mapped[str] = mapped_column(String(36), ForeignKey("memory_items.id"), index=True)
    reason: Mapped[str] = mapped_column(String(128), index=True)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="open", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    actor: Mapped[str] = mapped_column(String(255), default="unknown", index=True)
    action: Mapped[str] = mapped_column(String(128), index=True)
    resource_type: Mapped[str] = mapped_column(String(128), index=True)
    resource_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
