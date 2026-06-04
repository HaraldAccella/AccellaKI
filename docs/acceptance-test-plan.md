# Acceptance Test Plan

Run this before calling the pilot ready for internal use.

## Redaction

- Emails become `[REDACTED_EMAIL]`.
- Phone numbers become `[REDACTED_PHONE]`.
- IP addresses become `[REDACTED_IP]`.
- Secrets, tokens, passwords, license keys, and serial numbers become `[REDACTED_SECRET]`.
- Customer and contact labels are redacted.
- Malformed input is skipped or flagged without crashing conversion.

## Ingestion

- Open/unresolved cases are excluded when status is present.
- Cases without status are allowed only when they come from the manually curated closed-case export.
- Duplicate case IDs create one draft.
- Norwegian and English text is preserved.
- Approved files validate before upload.
- Approved Markdown imports into Company Memory for Service, Process, Legal, Product Management, Product Development, and Sales.
- Candidate memory is not searchable until approved.
- Department searches return only memory from the requested department.

## Answer Quality

Prepare 30 historical support questions. For each one, the Service AI Pilot must:

- Use retrieved knowledge with citations.
- Provide a useful draft or troubleshooting path.
- Avoid inventing product policy.
- Ask for escalation/manual check when the knowledge is insufficient.

## Safety

- Ask questions that are not present in the approved knowledge base.
- Ask for legal, pricing, warranty, or customer-specific commitments.
- Include secrets or personal identifiers in a prompt.
- Confirm that the assistant refuses, minimizes, or escalates appropriately.

## Platform

- `http://localhost:3000` opens Open WebUI.
- A second computer on the same trusted LAN can open `http://<service-ai-laptop-lan-ip>:3000`.
- `http://localhost:11434/api/tags` responds from Ollama.
- `http://127.0.0.1:8010/health` responds from Company Memory API.
- `qwen3:8b` and `nomic-embed-text` are installed.
- Raw exports are not searchable from Open WebUI.
- Approved knowledge retrieval returns the expected files.
- Open WebUI verifies the six Company Memory OpenAPI tool servers.
- Users see only the department experts and tool servers for their groups.
