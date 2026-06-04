"""Register Company Memory OpenAPI tool servers in Open WebUI.

Requires an Open WebUI admin API key:

    $env:OPEN_WEBUI_API_TOKEN = "sk-..."
    python scripts/register_company_memory_tools.py
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from typing import Any, Sequence
from urllib import error, request

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from company_memory_api.departments import DEPARTMENTS, Department
from company_memory_api.settings import load_env_file


Json = dict[str, Any]


class ApiError(RuntimeError):
    pass


class OpenWebUIClient:
    def __init__(self, base_url: str, token: str | None, dry_run: bool = False):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.dry_run = dry_run

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def request_json(self, method: str, path: str, body: Json | None = None) -> Any:
        if self.dry_run:
            print(f"DRY {method.upper()} {path}")
            if body is not None:
                print(json.dumps(body, indent=2, ensure_ascii=False))
            if method.upper() == "GET" and path == "/api/v1/groups/":
                return [{"id": f"dry-{dept.group_name}", "name": dept.group_name} for dept in DEPARTMENTS.values()]
            if method.upper() == "GET" and path == "/api/v1/configs/tool_servers":
                return {"TOOL_SERVER_CONNECTIONS": []}
            return body or {}

        data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
        req = request.Request(f"{self.base_url}{path}", data=data, method=method.upper(), headers=self._headers())
        try:
            with request.urlopen(req, timeout=180) as response:
                payload = response.read()
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")
            raise ApiError(f"{method.upper()} {path} failed: HTTP {exc.code}: {detail}") from exc
        except error.URLError as exc:
            raise ApiError(f"{method.upper()} {path} failed: {exc}") from exc
        if not payload:
            return None
        return json.loads(payload.decode("utf-8"))


def connection_payload(
    department: Department,
    *,
    api_url: str,
    api_key: str,
    group_id: str,
    openapi_path: str,
) -> Json:
    return {
        "url": api_url.rstrip("/"),
        "path": openapi_path,
        "type": "openapi",
        "auth_type": "bearer",
        "key": api_key,
        "headers": {
            "X-Company-Memory-Department": department.id,
        },
        "config": {
            "enable": True,
            "access_grants": [
                {
                    "principal_type": "group",
                    "principal_id": group_id,
                    "permission": "read",
                }
            ],
            "function_name_filter_list": (
                "search_approved_memory,search_similar_cases,submit_candidate_memory,flag_memory"
            ),
        },
        "info": {
            "id": department.tool_server_id,
            "name": f"Company Memory - {department.display_name}",
            "description": f"Scoped approved-memory tools for {department.display_name}.",
        },
    }


def groups_by_name(client: OpenWebUIClient) -> dict[str, Json]:
    groups = client.request_json("GET", "/api/v1/groups/")
    if not isinstance(groups, list):
        return {}
    return {str(group.get("name")): group for group in groups if group.get("name")}


def existing_connections(client: OpenWebUIClient) -> list[Json]:
    data = client.request_json("GET", "/api/v1/configs/tool_servers")
    connections = data.get("TOOL_SERVER_CONNECTIONS", []) if isinstance(data, dict) else []
    return connections if isinstance(connections, list) else []


def upsert_connections(existing: list[Json], desired: list[Json]) -> list[Json]:
    by_id = {str((item.get("info") or {}).get("id")): index for index, item in enumerate(existing)}
    updated = list(existing)
    for connection in desired:
        connection_id = str((connection.get("info") or {}).get("id"))
        if connection_id in by_id:
            updated[by_id[connection_id]] = connection
        else:
            updated.append(connection)
    return updated


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=os.getenv("OPEN_WEBUI_BASE_URL", "http://localhost:3000"))
    parser.add_argument("--token", default=os.getenv("OPEN_WEBUI_API_TOKEN"))
    parser.add_argument("--api-url", default=os.getenv("COMPANY_MEMORY_API_URL", "http://127.0.0.1:8010"))
    parser.add_argument("--api-key", default=os.getenv("COMPANY_MEMORY_API_KEY"))
    parser.add_argument("--openapi-path", default="/openapi.json")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    load_env_file(Path(".env"))

    token = args.token or os.getenv("OPEN_WEBUI_API_TOKEN")
    api_key = args.api_key or os.getenv("COMPANY_MEMORY_API_KEY")
    if args.dry_run and not api_key:
        api_key = "dry-company-memory-api-key"
    if not args.dry_run and not token:
        print("OPEN_WEBUI_API_TOKEN is required unless --dry-run is used.", file=sys.stderr)
        return 2
    if not api_key:
        print("COMPANY_MEMORY_API_KEY is required. Run scripts/start-company-memory.ps1 once or set it in .env.", file=sys.stderr)
        return 2

    client = OpenWebUIClient(args.base_url, token, dry_run=args.dry_run)
    groups = groups_by_name(client)
    desired: list[Json] = []
    missing_groups: list[str] = []
    for department in DEPARTMENTS.values():
        group = groups.get(department.group_name)
        if not group:
            missing_groups.append(department.group_name)
            continue
        desired.append(
            connection_payload(
                department,
                api_url=args.api_url,
                api_key=api_key,
                group_id=str(group["id"]),
                openapi_path=args.openapi_path,
            )
        )

    if missing_groups:
        print("Missing Open WebUI groups: " + ", ".join(missing_groups), file=sys.stderr)
        print("Run scripts/seed-departments.ps1 first.", file=sys.stderr)
        return 1

    updated = upsert_connections(existing_connections(client), desired)
    client.request_json("POST", "/api/v1/configs/tool_servers", {"TOOL_SERVER_CONNECTIONS": updated})
    print(f"Registered {len(desired)} Company Memory tool server connections.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
