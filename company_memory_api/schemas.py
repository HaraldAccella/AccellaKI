"""Pydantic request and response schemas for OpenAPI tools."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from .departments import department_ids


class DepartmentRequest(BaseModel):
    department: str = Field(description=f"Department ID. Allowed values: {', '.join(department_ids())}.")


class SearchApprovedMemoryRequest(DepartmentRequest):
    query: str = Field(min_length=3, description="Question or issue to search approved company memory for.")
    tags: list[str] | None = Field(default=None, description="Optional tag filter.")
    limit: int = Field(default=5, ge=1, le=10)


class SearchSimilarCasesRequest(DepartmentRequest):
    query: str = Field(min_length=3, description="Case symptoms or problem description.")
    product_area: str | None = Field(default=None, description="Optional exact product area filter.")
    limit: int = Field(default=5, ge=1, le=10)


class SubmitCandidateMemoryRequest(DepartmentRequest):
    statement: str = Field(min_length=10, description="Reusable knowledge statement proposed by the assistant or user.")
    memory_type: str = Field(default="knowledge_note", description="Type such as knowledge_note, case_resolution, policy, or process.")
    source_refs: list[dict[str, Any]] = Field(default_factory=list, description="Source references used for human review.")
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)


class FlagMemoryRequest(BaseModel):
    memory_id: str
    reason: str = Field(description="Reason such as outdated, incorrect, sensitive, contradictory, or unclear.")
    details: str | None = None


class ApproveMemoryRequest(BaseModel):
    memory_id: str
    approved_by: str = Field(default="admin")


class RejectMemoryRequest(BaseModel):
    memory_id: str
    rejected_by: str = Field(default="admin")
    reason: str


class SourceRef(BaseModel):
    type: str | None = None
    path: str | None = None
    file_hash: str | None = None
    case_id_hash: str | None = None
    source_date: str | None = None


class MemoryHit(BaseModel):
    id: str
    department: str
    memory_type: str
    statement: str
    confidence: float
    score: float
    tags: list[str]
    citations: list[SourceRef]


class SimilarCaseHit(BaseModel):
    id: str
    case_id_hash: str
    department: str
    product_area: str | None
    symptoms: str | None
    root_cause: str | None
    resolution: str | None
    verification: str | None
    score: float
    citations: list[SourceRef]


class ToolResponse(BaseModel):
    status: str
    message: str


class SearchMemoryResponse(ToolResponse):
    results: list[MemoryHit]


class SimilarCasesResponse(ToolResponse):
    results: list[SimilarCaseHit]


class SubmitCandidateMemoryResponse(ToolResponse):
    memory_id: str
    pii_warnings: list[str] = Field(default_factory=list)


class FlagMemoryResponse(ToolResponse):
    flag_id: str


class AdminMemoryResponse(ToolResponse):
    memory_id: str
    status: str
