"""FastAPI app exposing Company Memory as OpenAPI tools for Open WebUI."""

from __future__ import annotations

from fastapi import Depends, FastAPI, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from scripts.redaction import find_pii_findings

from .database import database_health, get_session, init_database
from .embeddings import EmbeddingError, OllamaEmbeddingClient
from .models import MemoryItem
from .repository import add_audit, create_flag, search_cases, search_memory
from .schemas import (
    AdminMemoryResponse,
    ApproveMemoryRequest,
    FlagMemoryRequest,
    FlagMemoryResponse,
    SearchApprovedMemoryRequest,
    SearchMemoryResponse,
    SearchSimilarCasesRequest,
    SimilarCasesResponse,
    SubmitCandidateMemoryRequest,
    SubmitCandidateMemoryResponse,
    RejectMemoryRequest,
    MemoryHit,
    SimilarCaseHit,
    SourceRef,
)
from .security import actor_from_request, enforce_department_lock, require_admin_key, require_api_key
from .settings import get_settings


app = FastAPI(
    title="Company Memory API",
    description=(
        "Local approved-memory and anonymized-case tools for Accella AI department experts. "
        "The API indexes approved Markdown memory only, never raw SuperOffice exports."
    ),
    version="0.1.0",
)


@app.on_event("startup")
def startup() -> None:
    try:
        init_database()
        app.state.company_memory_startup_error = None
    except Exception as exc:  # pragma: no cover - depends on local Postgres
        app.state.company_memory_startup_error = str(exc)


def source_refs(value) -> list[SourceRef]:
    refs = value if isinstance(value, list) else []
    return [SourceRef(**ref) for ref in refs if isinstance(ref, dict)]


def embed_query(text: str) -> list[float]:
    try:
        return OllamaEmbeddingClient(get_settings()).embed(text)
    except EmbeddingError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@app.get("/health", operation_id="health")
def health() -> dict[str, object]:
    settings = get_settings()
    ollama = OllamaEmbeddingClient(settings).health()
    return {
        "api": {"ok": True, "name": "Company Memory API"},
        "database": database_health(),
        "ollama": ollama,
        "startup_error": getattr(app.state, "company_memory_startup_error", None),
        "approved_knowledge_dir": str(settings.approved_knowledge_dir),
    }


@app.post(
    "/tools/search_approved_memory",
    operation_id="search_approved_memory",
    response_model=SearchMemoryResponse,
    dependencies=[Depends(require_api_key)],
)
def search_approved_memory(
    payload: SearchApprovedMemoryRequest,
    request: Request,
    session: Session = Depends(get_session),
) -> SearchMemoryResponse:
    """Search approved department memory and return cited snippets."""

    enforce_department_lock(request, payload.department)
    embedding = embed_query(payload.query)
    results = search_memory(
        session,
        settings=get_settings(),
        department=payload.department,
        query_embedding=embedding,
        tags=payload.tags,
        limit=payload.limit,
    )
    add_audit(
        session,
        actor=actor_from_request(request),
        action="search_approved_memory",
        resource_type="memory_item",
        payload={"department": payload.department, "query": payload.query, "limit": payload.limit},
    )
    hits = [
        MemoryHit(
            id=item.id,
            department=item.department,
            memory_type=item.memory_type,
            statement=item.statement,
            confidence=item.confidence,
            score=score,
            tags=item.tags or [],
            citations=source_refs(item.source_refs),
        )
        for item, score in results
    ]
    return SearchMemoryResponse(
        status="ok",
        message="Use these approved memory results only when they directly support the answer.",
        results=hits,
    )


@app.post(
    "/tools/search_similar_cases",
    operation_id="search_similar_cases",
    response_model=SimilarCasesResponse,
    dependencies=[Depends(require_api_key)],
)
def search_similar_cases(
    payload: SearchSimilarCasesRequest,
    request: Request,
    session: Session = Depends(get_session),
) -> SimilarCasesResponse:
    """Search anonymized resolved cases for a department."""

    enforce_department_lock(request, payload.department)
    embedding = embed_query(payload.query)
    results = search_cases(
        session,
        settings=get_settings(),
        department=payload.department,
        query_embedding=embedding,
        product_area=payload.product_area,
        limit=payload.limit,
    )
    add_audit(
        session,
        actor=actor_from_request(request),
        action="search_similar_cases",
        resource_type="support_case",
        payload={"department": payload.department, "query": payload.query, "limit": payload.limit},
    )
    hits = [
        SimilarCaseHit(
            id=item.id,
            case_id_hash=item.case_id_hash,
            department=item.department,
            product_area=item.product_area,
            symptoms=item.symptoms,
            root_cause=item.root_cause,
            resolution=item.resolution,
            verification=item.verification,
            score=score,
            citations=source_refs(item.source_refs),
        )
        for item, score in results
    ]
    return SimilarCasesResponse(
        status="ok",
        message="Use similar cases as drafts or patterns only; verify against the current case.",
        results=hits,
    )


@app.post(
    "/tools/submit_candidate_memory",
    operation_id="submit_candidate_memory",
    response_model=SubmitCandidateMemoryResponse,
    dependencies=[Depends(require_api_key)],
)
def submit_candidate_memory(
    payload: SubmitCandidateMemoryRequest,
    request: Request,
    session: Session = Depends(get_session),
) -> SubmitCandidateMemoryResponse:
    """Submit draft reusable memory for human review. It is not searchable until approved."""

    enforce_department_lock(request, payload.department)
    actor = actor_from_request(request)
    pii_warnings = find_pii_findings(payload.statement)
    item = MemoryItem(
        department=payload.department,
        memory_type=payload.memory_type,
        statement=payload.statement,
        status="candidate",
        visibility="department",
        confidence=payload.confidence,
        tags=[],
        source_refs=payload.source_refs,
    )
    session.add(item)
    session.flush()
    if pii_warnings:
        create_flag(
            session,
            memory_id=item.id,
            reason="possible_sensitive_data",
            details=", ".join(pii_warnings),
            actor=actor,
        )
    add_audit(
        session,
        actor=actor,
        action="submit_candidate_memory",
        resource_type="memory_item",
        resource_id=item.id,
        payload={"department": payload.department, "memory_type": payload.memory_type, "pii_warnings": pii_warnings},
    )
    return SubmitCandidateMemoryResponse(
        status="candidate",
        message="Candidate memory was stored for human review and is not searchable as approved memory.",
        memory_id=item.id,
        pii_warnings=pii_warnings,
    )


@app.post(
    "/tools/flag_memory",
    operation_id="flag_memory",
    response_model=FlagMemoryResponse,
    dependencies=[Depends(require_api_key)],
)
def flag_memory(
    payload: FlagMemoryRequest,
    request: Request,
    session: Session = Depends(get_session),
) -> FlagMemoryResponse:
    """Flag approved or candidate memory for human review."""

    actor = actor_from_request(request)
    item = session.get(MemoryItem, payload.memory_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Memory item not found.")
    enforce_department_lock(request, item.department)
    flag = create_flag(
        session,
        memory_id=payload.memory_id,
        reason=payload.reason,
        details=payload.details,
        actor=actor,
    )
    session.flush()
    return FlagMemoryResponse(status="ok", message="Memory was flagged for human review.", flag_id=flag.id)


@app.post(
    "/admin/approve_memory",
    operation_id="approve_memory",
    response_model=AdminMemoryResponse,
    dependencies=[Depends(require_admin_key)],
)
def approve_memory(
    payload: ApproveMemoryRequest,
    request: Request,
    session: Session = Depends(get_session),
) -> AdminMemoryResponse:
    """Approve candidate memory and make it searchable."""

    item = session.get(MemoryItem, payload.memory_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Memory item not found.")
    pii_warnings = find_pii_findings(item.statement)
    if pii_warnings:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Refusing to approve possible sensitive data: " + ", ".join(pii_warnings),
        )
    item.embedding = embed_query(item.statement)
    item.status = "approved"
    item.approved_by = payload.approved_by
    add_audit(
        session,
        actor=actor_from_request(request),
        action="approve_memory",
        resource_type="memory_item",
        resource_id=item.id,
        payload={"approved_by": payload.approved_by},
    )
    return AdminMemoryResponse(status="approved", message="Memory is now approved and searchable.", memory_id=item.id)


@app.post(
    "/admin/reject_memory",
    operation_id="reject_memory",
    response_model=AdminMemoryResponse,
    dependencies=[Depends(require_admin_key)],
)
def reject_memory(
    payload: RejectMemoryRequest,
    request: Request,
    session: Session = Depends(get_session),
) -> AdminMemoryResponse:
    """Reject candidate memory."""

    item = session.get(MemoryItem, payload.memory_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Memory item not found.")
    item.status = "rejected"
    add_audit(
        session,
        actor=actor_from_request(request),
        action="reject_memory",
        resource_type="memory_item",
        resource_id=item.id,
        payload={"rejected_by": payload.rejected_by, "reason": payload.reason},
    )
    return AdminMemoryResponse(status="rejected", message="Memory was rejected.", memory_id=item.id)
