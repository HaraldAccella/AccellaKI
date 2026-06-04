# Department Experts

This pilot uses one shared Open WebUI instance with one expert model wrapper per department.

## Current Departments

- Service: `branches/service/branch.manifest.json`, group `ai-service`, knowledge folder `memory/approved_knowledge/service/`.
- Process: `branches/process/branch.manifest.json`, group `ai-process`, knowledge folder `memory/approved_knowledge/process/`.
- Legal: `branches/legal/branch.manifest.json`, group `ai-legal`, knowledge folder `memory/approved_knowledge/legal/`.
- Product Management: `branches/product-management/branch.manifest.json`, group `ai-product-management`, knowledge folder `memory/approved_knowledge/product-management/`.
- Product Development: `branches/product-development/branch.manifest.json`, group `ai-product-development`, knowledge folder `memory/approved_knowledge/product-development/`.
- Sales: `branches/sales/branch.manifest.json`, group `ai-sales`, knowledge folder `memory/approved_knowledge/sales/`.

## Seeding

Generate an admin API key in Open WebUI, then run:

```powershell
$env:OPEN_WEBUI_API_TOKEN = "sk-your-open-webui-key"
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\seed-departments.ps1
```

Dry run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\seed-departments.ps1 -DryRun
```

The seeding script creates or updates groups, knowledge collections, prompts, skills, and model wrappers.

Each model wrapper references a department-scoped Company Memory OpenAPI tool server ID:

- `server:company-memory-service`
- `server:company-memory-process`
- `server:company-memory-legal`
- `server:company-memory-product-management`
- `server:company-memory-product-development`
- `server:company-memory-sales`

Register these tool servers after starting the Company Memory API:

```powershell
$env:OPEN_WEBUI_API_TOKEN = "sk-your-open-webui-key"
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\register-company-memory-tools.ps1
```

## Access

Users must be members of a department group to see that department expert:

- `ai-service` can read `Service AI`.
- `ai-process` can read `Process AI`.
- `ai-legal` can read `Legal AI`.
- `ai-product-management` can read `Product Management AI`.
- `ai-product-development` can read `Product Development AI`.
- `ai-sales` can read `Sales AI`.

Add or remove users from groups in `Admin Panel > Users > Groups`.

Or add users by email locally:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\add-openwebui-group-member.ps1 -GroupName ai-service -UserEmail user@example.com
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\add-openwebui-group-member.ps1 -GroupName ai-process -UserEmail user@example.com
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\add-openwebui-group-member.ps1 -GroupName ai-sales -UserEmail user@example.com
```

## New Departments

Copy the Process branch as a template:

1. Create `memory/approved_knowledge/<department>/`.
2. Create `branches/<department>/branch.manifest.json`.
3. Use a group named `ai-<department>`.
4. Use a model ID named `<department>-ai`.
5. Add department-specific prompt and skill files.
6. Seed the manifest with `scripts/seed_openwebui_branch.py`.
