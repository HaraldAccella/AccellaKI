# Open WebUI Branch Seeding

Open WebUI can be fed externally through its API. Use this for repeatable branch setup instead of clicking everything into the UI by hand.

## API Token

1. Open <http://localhost:3000>.
2. Create or use an admin account.
3. Enable API keys in `Admin Panel > Settings > General` if needed.
4. Generate a key in `Settings > Account > API Keys`.
5. Store it only in your local process, for example:

   ```powershell
   $env:OPEN_WEBUI_API_TOKEN = "sk-your-key"
   ```

API keys inherit the user permissions of the account that created them. Use a dedicated service account later.

## Seed The Service Branch

Dry run:

```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" .\scripts\seed_openwebui_branch.py .\branches\service\branch.manifest.json --dry-run
```

Apply:

```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" .\scripts\seed_openwebui_branch.py .\branches\service\branch.manifest.json
```

The script creates or updates:

- `Admin Panel > Groups`
- `Workspace > Knowledge`
- `Workspace > Prompts`
- `Workspace > Skills`
- `Workspace > Tools`
- `Workspace > Models`

Only approved Markdown files should be referenced by branch manifests.

Use `default_access_grants` in each branch manifest to decide who can read seeded resources. Department manifests should use group grants, for example `principal_type: group` plus `group_name: ai-service`. The seeding script resolves group names to Open WebUI group IDs.

## Register Company Memory Tools

The branch seeding script writes model `toolIds`, but the external OpenAPI tool server connections are registered separately:

```powershell
$env:OPEN_WEBUI_API_TOKEN = "sk-your-key"
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\register-company-memory-tools.ps1
```

The registration script creates one locked OpenAPI connection per department. Each connection sends `X-Company-Memory-Department`, so a department expert cannot retrieve another department's memory through that connection.

## Branch Strategy

Use one Open WebUI instance with branch-specific groups and model wrappers for the pilot. This gives shared administration and easier reuse of common knowledge. Use separate Open WebUI instances only when a branch needs hard isolation or a different compliance boundary.
