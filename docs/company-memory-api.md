# Company Memory API

The Company Memory API is a local FastAPI service that gives Open WebUI controlled memory tools without indexing raw exports. It stores approved Markdown memory and anonymized resolved cases in Postgres + pgvector.

## Runtime

Start the API:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-company-memory.ps1
```

The script:

- creates `.venv-company-memory`
- installs the local Python package
- generates `COMPANY_MEMORY_API_KEY` and `COMPANY_MEMORY_ADMIN_API_KEY` in `.env` if missing
- starts Postgres + pgvector through `docker-compose.company-memory.yml` when Docker is available
- starts FastAPI at `http://127.0.0.1:8010`

Stop it:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\stop-company-memory.ps1
```

Stop API and database:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\stop-company-memory.ps1 -StopDatabase
```

## Ingestion

Only approved department folders are read:

```text
memory/approved_knowledge/service/
memory/approved_knowledge/process/
memory/approved_knowledge/legal/
memory/approved_knowledge/product-management/
memory/approved_knowledge/product-development/
memory/approved_knowledge/sales/
```

Run ingestion:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\ingest-approved-memory.ps1
```

Run only one department:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\ingest-approved-memory.ps1 -Department service
```

Files must have approved frontmatter, `pii_checked: true`, and the standard case-note sections. Files with possible PII, raw transcript markers, or missing metadata are rejected.

## Open WebUI Registration

After department manifests are seeded, register the OpenAPI tool server connections:

```powershell
$env:OPEN_WEBUI_API_TOKEN = "sk-your-open-webui-admin-key"
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\register-company-memory-tools.ps1
```

The script creates one connection per department, for example `company-memory-service` and `company-memory-legal`. Each connection includes:

- bearer auth using `COMPANY_MEMORY_API_KEY`
- group read grants for the matching `ai-*` group
- `X-Company-Memory-Department` header to lock retrieval to one department
- enabled tool functions: `search_approved_memory`, `search_similar_cases`, `submit_candidate_memory`, and `flag_memory`

The admin approve/reject endpoints exist in the API but are not exposed to department users through these tool connections.

## Tool Endpoints

- `GET /health`
- `POST /tools/search_approved_memory`
- `POST /tools/search_similar_cases`
- `POST /tools/submit_candidate_memory`
- `POST /tools/flag_memory`
- `POST /admin/approve_memory`
- `POST /admin/reject_memory`

All tool searches require a valid department and return citations. Candidate memory is stored for review but is not searchable until approved.

## Current Limitation

Docker Desktop is required for the planned Postgres + pgvector database. If Docker is not installed, the API code and OpenAPI schema are present, but database-backed search and ingestion cannot run until Docker is repaired or an external Postgres + pgvector database is configured in `COMPANY_MEMORY_DATABASE_URL`.
