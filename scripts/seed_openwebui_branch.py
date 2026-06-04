"""Seed Open WebUI branch resources from a local manifest.

Requires an Open WebUI API key:

    $env:OPEN_WEBUI_API_TOKEN = "sk-..."
    python scripts/seed_openwebui_branch.py branches/service/branch.manifest.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import os
from pathlib import Path
import sys
from typing import Any, Dict, Iterable, List, Sequence
from urllib import error, parse, request


Json = Dict[str, Any]


class ApiError(RuntimeError):
    pass


class OpenWebUIClient:
    def __init__(self, base_url: str, token: str | None, dry_run: bool = False):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.dry_run = dry_run

    def _headers(self, content_type: str | None = "application/json") -> dict[str, str]:
        headers: dict[str, str] = {}
        if content_type:
            headers["Content-Type"] = content_type
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def request_json(self, method: str, path: str, body: Json | None = None) -> Any:
        url = f"{self.base_url}{path}"
        if self.dry_run:
            print(f"DRY {method.upper()} {path}")
            if body is not None:
                print(json.dumps(body, indent=2, ensure_ascii=False))
            if method.upper() == "GET":
                return {"items": [], "total": 0}
            return {"id": f"dry-{stable_id(path)}", **(body or {})}

        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        req = request.Request(url, data=data, method=method.upper(), headers=self._headers())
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

    def upload_file(self, path: Path, metadata: Json, process_now: bool = True) -> Any:
        endpoint = "/api/v1/files/?" + parse.urlencode(
            {"process": "true", "process_in_background": "false" if process_now else "true"}
        )
        if self.dry_run:
            print(f"DRY POST {endpoint} file={path} metadata={metadata}")
            return {"id": f"dry-file-{stable_id(str(path))}", "filename": path.name}

        boundary = f"----service-ai-{stable_id(path.name)}"
        body = multipart_body(boundary, path, metadata)
        headers = self._headers(content_type=f"multipart/form-data; boundary={boundary}")
        req = request.Request(f"{self.base_url}{endpoint}", data=body, method="POST", headers=headers)
        try:
            with request.urlopen(req, timeout=300) as response:
                payload = response.read()
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")
            raise ApiError(f"POST {endpoint} failed for {path}: HTTP {exc.code}: {detail}") from exc
        return json.loads(payload.decode("utf-8"))


def stable_id(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8", "replace")).hexdigest()[:12]


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def multipart_body(boundary: str, file_path: Path, metadata: Json) -> bytes:
    content_type = mimetypes.guess_type(file_path.name)[0] or "text/markdown"
    file_bytes = file_path.read_bytes()
    parts: list[bytes] = []

    def add_field(name: str, value: str) -> None:
        parts.append(f"--{boundary}\r\n".encode())
        parts.append(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode())
        parts.append(value.encode("utf-8"))
        parts.append(b"\r\n")

    add_field("metadata", json.dumps(metadata, ensure_ascii=False))
    parts.append(f"--{boundary}\r\n".encode())
    parts.append(
        (
            f'Content-Disposition: form-data; name="file"; filename="{file_path.name}"\r\n'
            f"Content-Type: {content_type}\r\n\r\n"
        ).encode()
    )
    parts.append(file_bytes)
    parts.append(b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts)


def read_manifest(path: Path) -> Json:
    return json.loads(path.read_text(encoding="utf-8"))


def resolve_path(manifest_path: Path, value: str) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    return (manifest_path.parent / path).resolve()


def read_text_field(manifest_path: Path, item: Json, field: str, file_field: str) -> str:
    if field in item:
        return str(item[field])
    if file_field in item:
        return resolve_path(manifest_path, item[file_field]).read_text(encoding="utf-8")
    return ""


def list_items(client: OpenWebUIClient, path: str) -> list[Json]:
    data = client.request_json("GET", path)
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        items = data.get("items")
        if isinstance(items, list):
            return items
    return []


def find_by(items: Iterable[Json], key: str, value: str) -> Json | None:
    for item in items:
        if item.get(key) == value:
            return item
    return None


def resolve_access_grants(grants: list[dict], group_by_name: dict[str, Json]) -> list[dict]:
    resolved: list[dict] = []
    for grant in grants:
        item = dict(grant)
        if item.get("principal_type") == "group" and "group_name" in item:
            group_name = str(item.pop("group_name"))
            group = group_by_name.get(group_name)
            if not group:
                raise ApiError(f"Access grant references unknown group_name: {group_name}")
            item["principal_id"] = group["id"]
        resolved.append(item)
    return resolved


def access_grants(manifest: Json, item: Json, group_by_name: dict[str, Json]) -> list[dict]:
    grants = item.get("access_grants", manifest.get("default_access_grants", [])) or []
    return resolve_access_grants(grants, group_by_name)


def ensure_group(client: OpenWebUIClient, item: Json) -> Json:
    existing = find_by(list_items(client, "/api/v1/groups/"), "name", item["name"])
    payload = {
        "name": item["name"],
        "description": item.get("description", ""),
        "permissions": item.get("permissions"),
        "data": item.get("data"),
    }
    if existing:
        result = client.request_json("POST", f"/api/v1/groups/id/{existing['id']}/update", payload)
        print(f"Updated group: {item['name']}")
        return result or existing
    result = client.request_json("POST", "/api/v1/groups/create", payload)
    print(f"Created group: {item['name']}")
    return result


def ensure_knowledge(client: OpenWebUIClient, manifest: Json, item: Json, group_by_name: dict[str, Json]) -> Json:
    existing = find_by(list_items(client, "/api/v1/knowledge/"), "name", item["name"])
    payload = {
        "name": item["name"],
        "description": item.get("description", ""),
        "access_grants": access_grants(manifest, item, group_by_name),
    }
    if existing:
        result = client.request_json("POST", f"/api/v1/knowledge/{existing['id']}/update", payload)
        print(f"Updated knowledge: {item['name']}")
        return result or existing
    result = client.request_json("POST", "/api/v1/knowledge/create", payload)
    print(f"Created knowledge: {item['name']}")
    return result


def existing_knowledge_hashes(client: OpenWebUIClient, knowledge_id: str) -> set[str]:
    try:
        data = client.request_json("GET", f"/api/v1/knowledge/{knowledge_id}/files")
    except ApiError:
        return set()
    hashes: set[str] = set()
    items = data.get("items", []) if isinstance(data, dict) else []
    for item in items:
        meta = item.get("meta") or {}
        for candidate in [
            item.get("hash"),
            meta.get("file_hash"),
            (meta.get("data") or {}).get("file_hash") if isinstance(meta.get("data"), dict) else None,
        ]:
            if candidate:
                hashes.add(str(candidate))
    return hashes


def upload_knowledge_files(
    client: OpenWebUIClient,
    manifest_path: Path,
    branch_id: str,
    item: Json,
    knowledge: Json,
) -> None:
    source_dir = resolve_path(manifest_path, item["source_dir"])
    pattern = item.get("glob", "*.md")
    files = sorted(path for path in source_dir.glob(pattern) if path.is_file() and path.name.lower() != "readme.md")
    known_hashes = existing_knowledge_hashes(client, knowledge["id"]) if not client.dry_run else set()

    if not files:
        print(f"No files to upload for knowledge: {item['name']} ({source_dir})")
        return

    for path in files:
        digest = file_hash(path)
        if digest in known_hashes:
            print(f"Skip unchanged knowledge file: {path.name}")
            continue
        metadata = {
            "knowledge_id": knowledge["id"],
            "branch_id": branch_id,
            "source_path": str(path),
            "file_hash": digest,
        }
        client.upload_file(path, metadata, process_now=True)
        print(f"Uploaded knowledge file: {path.name}")


def ensure_prompt(
    client: OpenWebUIClient,
    manifest_path: Path,
    manifest: Json,
    item: Json,
    group_by_name: dict[str, Json],
) -> Json:
    existing = find_by(list_items(client, "/api/v1/prompts/list"), "command", item["command"])
    payload = {
        "command": item["command"],
        "name": item["name"],
        "content": read_text_field(manifest_path, item, "content", "content_file"),
        "data": item.get("data", {}),
        "meta": item.get("meta", {}),
        "tags": item.get("tags", []),
        "access_grants": access_grants(manifest, item, group_by_name),
        "commit_message": f"Seeded from branch manifest {manifest.get('branch_id')}",
        "is_production": True,
    }
    if existing:
        result = client.request_json("POST", f"/api/v1/prompts/id/{existing['id']}/update", payload)
        print(f"Updated prompt: {item['command']}")
        return result or existing
    result = client.request_json("POST", "/api/v1/prompts/create", payload)
    print(f"Created prompt: {item['command']}")
    return result


def ensure_skill(
    client: OpenWebUIClient,
    manifest_path: Path,
    manifest: Json,
    item: Json,
    group_by_name: dict[str, Json],
) -> Json:
    existing = find_by(list_items(client, "/api/v1/skills/list"), "id", item["id"])
    payload = {
        "id": item["id"],
        "name": item["name"],
        "description": item.get("description"),
        "content": read_text_field(manifest_path, item, "content", "content_file"),
        "meta": {"tags": item.get("tags", [])},
        "is_active": item.get("is_active", True),
        "access_grants": access_grants(manifest, item, group_by_name),
    }
    if existing:
        result = client.request_json("POST", f"/api/v1/skills/id/{item['id']}/update", payload)
        print(f"Updated skill: {item['id']}")
        return result or existing
    result = client.request_json("POST", "/api/v1/skills/create", payload)
    print(f"Created skill: {item['id']}")
    return result


def ensure_tool(
    client: OpenWebUIClient,
    manifest_path: Path,
    manifest: Json,
    item: Json,
    group_by_name: dict[str, Json],
) -> Json:
    existing = find_by(list_items(client, "/api/v1/tools/list"), "id", item["id"])
    payload = {
        "id": item["id"],
        "name": item["name"],
        "content": read_text_field(manifest_path, item, "content", "content_file"),
        "meta": item.get("meta", {"description": item.get("description", ""), "manifest": {}}),
        "access_grants": access_grants(manifest, item, group_by_name),
    }
    if existing:
        result = client.request_json("POST", f"/api/v1/tools/id/{item['id']}/update", payload)
        print(f"Updated tool: {item['id']}")
        return result or existing
    result = client.request_json("POST", "/api/v1/tools/create", payload)
    print(f"Created tool: {item['id']}")
    return result


def ensure_model(
    client: OpenWebUIClient,
    manifest_path: Path,
    manifest: Json,
    item: Json,
    knowledge_by_key: dict[str, Json],
    group_by_name: dict[str, Json],
) -> Json:
    existing = find_by(list_items(client, "/api/v1/models/list"), "id", item["id"])
    knowledge_refs = []
    for key in item.get("knowledge", []):
        knowledge = knowledge_by_key.get(key)
        if knowledge:
            knowledge_refs.append({"type": "collection", "id": knowledge["id"], "name": knowledge["name"]})

    meta = {
        **item.get("meta", {}),
        "description": item.get("description", item.get("meta", {}).get("description", "")),
        "tags": [{"name": tag} for tag in item.get("tags", [])],
        "knowledge": knowledge_refs,
        "skills": item.get("skills", []),
        "toolIds": item.get("tools", []),
    }
    params = {
        **item.get("params", {}),
        "system": read_text_field(manifest_path, item, "system_prompt", "system_prompt_file"),
    }
    payload = {
        "id": item["id"],
        "base_model_id": item.get("base_model_id"),
        "name": item["name"],
        "meta": meta,
        "params": params,
        "access_grants": access_grants(manifest, item, group_by_name),
        "is_active": item.get("is_active", True),
    }
    if existing:
        result = client.request_json("POST", "/api/v1/models/model/update", payload)
        print(f"Updated model wrapper: {item['id']}")
        return result or existing
    result = client.request_json("POST", "/api/v1/models/create", payload)
    print(f"Created model wrapper: {item['id']}")
    return result


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--base-url", default=os.getenv("OPEN_WEBUI_BASE_URL", "http://localhost:3000"))
    parser.add_argument("--token", default=os.getenv("OPEN_WEBUI_API_TOKEN"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    manifest_path = args.manifest.resolve()
    manifest = read_manifest(manifest_path)

    if not args.dry_run and not args.token:
        print("OPEN_WEBUI_API_TOKEN is required unless --dry-run is used.", file=sys.stderr)
        return 2

    client = OpenWebUIClient(args.base_url, args.token, dry_run=args.dry_run)
    branch_id = manifest["branch_id"]

    group_by_name: dict[str, Json] = {}
    for item in list_items(client, "/api/v1/groups/"):
        if item.get("name"):
            group_by_name[item["name"]] = item

    for item in manifest.get("groups", []):
        group = ensure_group(client, item)
        group_by_name[item["name"]] = group

    knowledge_by_key: dict[str, Json] = {}
    for item in manifest.get("knowledge", []):
        knowledge = ensure_knowledge(client, manifest, item, group_by_name)
        knowledge_by_key[item["key"]] = knowledge
        upload_knowledge_files(client, manifest_path, branch_id, item, knowledge)

    for item in manifest.get("prompts", []):
        ensure_prompt(client, manifest_path, manifest, item, group_by_name)

    for item in manifest.get("skills", []):
        ensure_skill(client, manifest_path, manifest, item, group_by_name)

    for item in manifest.get("tools", []):
        ensure_tool(client, manifest_path, manifest, item, group_by_name)

    for item in manifest.get("models", []):
        ensure_model(client, manifest_path, manifest, item, knowledge_by_key, group_by_name)

    print("Branch seed complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
