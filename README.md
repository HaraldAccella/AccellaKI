# Local Service AI Knowledge Pilot

Local, internal support-assistant pilot for converting closed SuperOffice support cases into anonymized Markdown knowledge files.

The localhost/LAN UI is branded as `Accella AI (Open WebUI)` through update-safe configuration. Open WebUI branding remains visible; no package or Docker image branding files are replaced.

The first version is deliberately human-in-the-loop:

- Raw SuperOffice exports stay in `memory/raw_exports/` and are never indexed.
- Draft case notes are generated into `memory/draft_case_notes/`.
- Only human-reviewed files in `memory/approved_knowledge/` are imported into Open WebUI or Onyx.
- The assistant suggests grounded draft answers with citations; employees decide what to send.

The simplified V1 now also includes a separate local `Company Memory API` for Open WebUI tools. It stores approved memory and anonymized resolved cases in Postgres + pgvector, while Open WebUI remains the employee-facing chat UI.

## Quick Start

1. Install prerequisites:

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\install-prereqs.ps1
   ```

   Reboot if Windows, WSL2, Docker Desktop, or GPU support asks for it.

2. Start Ollama and Open WebUI:

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-service-ai.ps1
   ```

   Open WebUI will be available at <http://localhost:3000>. Ollama listens on <http://localhost:11434>.

   If Docker Desktop cannot install or start yet, use the native Python fallback:

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\install-openwebui-native.ps1
   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-openwebui-native.ps1
   ```

3. Export a small set of closed SuperOffice cases into `memory/raw_exports/`.

4. Generate draft notes:

   ```powershell
   python .\scripts\convert_superoffice_export.py .\memory\raw_exports --output .\memory\draft_case_notes
   ```

5. Review each draft manually, remove unnecessary details, verify redaction, then approve:

   ```powershell
   python .\scripts\approve_case_note.py .\memory\draft_case_notes\CASE_FILE.md --pii-checked
   ```

6. Validate approved knowledge before importing:

   ```powershell
   python .\scripts\validate_knowledge.py .\memory\approved_knowledge
   ```

7. Seed department experts after creating an Open WebUI admin API key:

   ```powershell
   $env:OPEN_WEBUI_API_TOKEN = "sk-your-open-webui-key"
   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\seed-departments.ps1
   ```

For repeatable setup across departments, use branch manifests in `branches/` and seed them through the Open WebUI API. See `docs/department-experts.md` and `docs/openwebui-branch-seeding.md`.

8. Start the Company Memory API after Docker Desktop is available:

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-company-memory.ps1
   ```

   This creates `.venv-company-memory`, starts Postgres + pgvector through `docker-compose.company-memory.yml`, and serves the tool API at <http://127.0.0.1:8010>.

9. Ingest approved Markdown into Company Memory:

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\ingest-approved-memory.ps1
   ```

10. Register department-scoped OpenAPI tool servers in Open WebUI:

   ```powershell
   $env:OPEN_WEBUI_API_TOKEN = "sk-your-open-webui-admin-key"
   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\register-company-memory-tools.ps1
   ```

See `docs/company-memory-api.md` for details.

## LAN Access

The native and Docker launchers bind Open WebUI to `0.0.0.0` by default, so coworkers on the same trusted network can open the LAN URL printed by the start script, usually:

```text
http://YOUR-LAN-IP:3000
```

If the page opens locally but not from another computer, open PowerShell as Administrator and allow inbound LAN traffic:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\allow-openwebui-lan-firewall.ps1
```

If Windows shows the active network as `Public`, switch only a trusted office/home network to `Private` first:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\set-current-network-private.ps1
```

Keep this on trusted `Private` or `Domain` networks only. Use `.\scripts\start-openwebui-native.ps1 -HostAddress 127.0.0.1` when you want localhost-only access again.

## Recommended Model Defaults

- Chat model: `qwen3:8b`
- Embedding model: `nomic-embed-text`
- Retrieval: Focused Retrieval/RAG
- Context length: at least 8192; use 16000+ if performance allows.

See `configs/openwebui/` for the system prompt and recommended Open WebUI settings.

## Department Experts

The pilot uses one Open WebUI instance with one model wrapper per department:

- `Service AI` uses `memory/approved_knowledge/service/` and group `ai-service`.
- `Process AI` uses `memory/approved_knowledge/process/` and group `ai-process`.
- `Legal AI` uses `memory/approved_knowledge/legal/` and group `ai-legal`.
- `Product Management AI` uses `memory/approved_knowledge/product-management/` and group `ai-product-management`.
- `Product Development AI` uses `memory/approved_knowledge/product-development/` and group `ai-product-development`.
- `Sales AI` uses `memory/approved_knowledge/sales/` and group `ai-sales`.

Ordinary users must be added to the matching Open WebUI group before they can see a department expert.

## Sharing Models With Users

Open WebUI shows raw Ollama models to admins, but ordinary users need the models to be shared inside Open WebUI. After pulling a new local chat model, share all local chat-capable models with signed-in users:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\share-openwebui-local-models.ps1
```

To share only specific models:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\share-openwebui-local-models.ps1 -ModelIds qwen3:8b,llama3.1:8b
```

Embedding-only models such as `nomic-embed-text` are left out of the user model picker. Restart Open WebUI if users do not see newly shared models immediately.

If PowerShell blocks local scripts, use the `powershell -NoProfile -ExecutionPolicy Bypass -File ...` form shown above. This bypasses policy only for that one command.

If `python` still opens the Microsoft Store alias after installation, open a new terminal or use:

```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" .\scripts\convert_superoffice_export.py .\memory\raw_exports --output .\memory\draft_case_notes
```

## Docker/WSL Repair

Docker Desktop requires an elevated Windows install path. If the normal prerequisite script cannot complete Docker, open PowerShell as Administrator and run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\repair-wsl-docker-admin.ps1
```

The current native Open WebUI setup does not require Docker; Docker is only needed for the containerized route and later heavier deployments such as Onyx CE.

## Compliance Posture

This is an internal decision-support tool, not a customer-facing chatbot and not an automated decision system. Keep the data flow documented in `docs/lightweight-dpia.md`, and do not import raw transcripts into the knowledge base.
