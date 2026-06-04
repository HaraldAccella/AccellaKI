# Lightweight DPIA / Data Processing Note

This document is the working privacy and compliance note for the local Accella AI / Company Memory pilot. Complete it before importing a full support archive or adding broad department knowledge.

## Purpose

Internal decision support. The system helps employees find reusable approved knowledge, resolved support patterns, and draft answers for Service, Process, Legal, Product Management, Product Development, and Sales. It does not contact customers, update tickets, approve contracts, change production systems, or make automated decisions.

## Data Categories

- Historical closed support conversations from SuperOffice.
- Technical case descriptions, product names, symptoms, and resolutions.
- Approved internal process, legal, product, development, and sales notes.
- Candidate memory submitted by employees or AI assistants for later human review.
- Audit logs for memory search, submission, approval, rejection, and flags.
- Potential personal data in raw exports: names, email addresses, phone numbers, customer identifiers, license keys, serial numbers, IP addresses, and free-text identifiers.

## Data Flow

1. Export a small closed-case sample from SuperOffice.
2. Store raw exports in `memory/raw_exports/`.
3. Run redaction and draft conversion into `memory/draft_case_notes/`.
4. Human-review drafts, remove unnecessary details, and approve.
5. Index only `memory/approved_knowledge/<department>/` in Open WebUI and Company Memory.
6. Company Memory stores approved memory and anonymized resolved cases in local Postgres + pgvector.
7. Open WebUI calls Company Memory through department-scoped OpenAPI tool servers.
8. Use Open WebUI locally for internal suggestions.

## Legal/Risk Classification

- Intended AI Act/Nkom posture: limited-risk internal decision-support/customer-service support tool.
- GDPR posture: personal data is present in raw source material, so privacy by design, data minimisation, purpose limitation, access control, and transparency must be documented.
- No automated decisions, no customer-facing bot, no direct ticket action in v1.

## Risk Controls

- Raw exports are separated and never indexed.
- Approved knowledge contains summaries, not transcript dumps.
- Redaction checks block common emails, phones, secrets, IDs, and license-key patterns.
- Human review is required before indexing.
- The assistant prompt requires citations and "I do not know" when evidence is insufficient.
- Company Memory tool connections are department-scoped and group-gated in Open WebUI.
- Candidate memory is not searchable until approved.
- First rollout is limited to internal users on a trusted local network.

## Retention

- Raw pilot exports: delete after approved notes are produced and verified, unless a lawful business reason is documented.
- Draft notes: delete rejected drafts.
- Approved notes: review at least every 6 months or when product policy changes.
- Candidate memory: approve, reject, or delete during normal review.
- Audit logs: keep long enough for pilot troubleshooting and compliance review, then define a retention period with the privacy owner.

## Open Items

- Confirm lawful basis and privacy notice wording with the company privacy owner.
- Confirm whether any support cases include special-category personal data; exclude those from v1 unless separately assessed.
- Define the owner for knowledge approval and removal requests.
