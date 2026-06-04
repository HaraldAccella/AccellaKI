"""Department definitions shared by manifests, API validation, and tooling."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Department:
    id: str
    display_name: str
    group_name: str
    model_id: str
    knowledge_name: str
    tool_server_id: str
    guardrail: str


DEPARTMENTS: dict[str, Department] = {
    "service": Department(
        id="service",
        display_name="Service",
        group_name="ai-service",
        model_id="service-ai",
        knowledge_name="Service AI Knowledge",
        tool_server_id="company-memory-service",
        guardrail="Support troubleshooting, known fixes, escalation paths, and reusable replies.",
    ),
    "process": Department(
        id="process",
        display_name="Process",
        group_name="ai-process",
        model_id="process-ai",
        knowledge_name="Process AI Knowledge",
        tool_server_id="company-memory-process",
        guardrail="Internal workflows, SOPs, handoffs, quality checks, and operational rules.",
    ),
    "legal": Department(
        id="legal",
        display_name="Legal",
        group_name="ai-legal",
        model_id="legal-ai",
        knowledge_name="Legal AI Knowledge",
        tool_server_id="company-memory-legal",
        guardrail="Internal legal knowledge retrieval only; no binding legal advice or approvals.",
    ),
    "product-management": Department(
        id="product-management",
        display_name="Product Management",
        group_name="ai-product-management",
        model_id="product-management-ai",
        knowledge_name="Product Management AI Knowledge",
        tool_server_id="company-memory-product-management",
        guardrail="Roadmap context, feature intent, customer needs, prioritization notes, and release rationale.",
    ),
    "product-development": Department(
        id="product-development",
        display_name="Product Development",
        group_name="ai-product-development",
        model_id="product-development-ai",
        knowledge_name="Product Development AI Knowledge",
        tool_server_id="company-memory-product-development",
        guardrail="Technical implementation knowledge, architecture notes, debugging patterns, and code-adjacent guidance.",
    ),
    "sales": Department(
        id="sales",
        display_name="Sales",
        group_name="ai-sales",
        model_id="sales-ai",
        knowledge_name="Sales AI Knowledge",
        tool_server_id="company-memory-sales",
        guardrail="Approved positioning, qualification notes, sales process, product fit, and objection handling.",
    ),
}


def department_ids() -> list[str]:
    return list(DEPARTMENTS)


def get_department(department_id: str) -> Department:
    try:
        return DEPARTMENTS[department_id]
    except KeyError as exc:
        allowed = ", ".join(department_ids())
        raise ValueError(f"Unknown department '{department_id}'. Allowed departments: {allowed}") from exc
