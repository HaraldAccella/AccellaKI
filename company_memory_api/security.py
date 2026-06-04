"""Authentication and department lock checks."""

from __future__ import annotations

from fastapi import Header, HTTPException, Request, status

from .departments import get_department
from .settings import get_settings


def actor_from_request(request: Request) -> str:
    for header in ["X-OpenWebUI-User-Email", "X-User-Email", "X-Actor"]:
        value = request.headers.get(header)
        if value:
            return value
    return "openwebui-tool"


def require_api_key(authorization: str | None = Header(default=None)) -> None:
    settings = get_settings()
    expected = settings.api_key
    if not expected:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="COMPANY_MEMORY_API_KEY is not set.")
    if authorization != f"Bearer {expected}":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Company Memory API key.")


def require_admin_key(authorization: str | None = Header(default=None)) -> None:
    settings = get_settings()
    expected = settings.admin_api_key or settings.api_key
    if not expected:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Company Memory admin key is not set.")
    if authorization != f"Bearer {expected}":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Company Memory admin key.")


def enforce_department_lock(request: Request, department: str) -> None:
    try:
        get_department(department)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    locked_department = request.headers.get("X-Company-Memory-Department")
    if locked_department and locked_department != department:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"This tool connection is locked to department '{locked_department}'.",
        )
