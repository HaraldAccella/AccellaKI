"""Share local Open WebUI/Ollama chat models with signed-in users.

Open WebUI exposes raw Ollama models to admins by default, but ordinary users
need a model record plus a read access grant.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path


DISPLAY_NAMES = {
    "qwen3:8b": "Qwen3 8B",
    "gemma4:latest": "Gemma 4",
}


def is_chat_model(model: dict) -> bool:
    capabilities = set(model.get("capabilities") or [])
    if capabilities:
        return "completion" in capabilities or "chat" in capabilities

    model_id = (model.get("model") or model.get("name") or "").lower()
    family = ((model.get("details") or {}).get("family") or "").lower()
    if "embed" in model_id or family in {"nomic-bert"}:
        return False
    return bool(model_id)


def fetch_ollama_chat_models(base_url: str) -> list[str]:
    url = base_url.rstrip("/") + "/api/tags"
    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise SystemExit(f"Could not read Ollama models from {url}: {exc}") from exc

    model_ids = []
    for model in payload.get("models", []):
        model_id = model.get("model") or model.get("name")
        if model_id and is_chat_model(model):
            model_ids.append(model_id)

    return sorted(set(model_ids))


def backup_database(db_path: Path, backup_path: Path) -> None:
    source = sqlite3.connect(db_path)
    backup = sqlite3.connect(backup_path)
    try:
        source.backup(backup)
    finally:
        backup.close()
        source.close()


def share_models(db_path: Path, model_ids: list[str]) -> None:
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row

    try:
        con.execute("pragma busy_timeout=10000")
        admin = con.execute(
            "select id from user where role = 'admin' order by created_at limit 1"
        ).fetchone()
        if not admin:
            raise SystemExit("No admin user found. Create the first Open WebUI admin account first.")

        owner_id = admin["id"]
        now = int(time.time())

        for model_id in model_ids:
            name = DISPLAY_NAMES.get(model_id, model_id)
            meta = {
                "description": "Shared local Ollama chat model for internal Service AI testing.",
                "tags": [{"name": "local"}, {"name": "service-ai"}],
            }
            params = {}

            existing = con.execute("select id from model where id = ?", (model_id,)).fetchone()
            if existing:
                con.execute(
                    """
                    update model
                       set user_id = ?,
                           base_model_id = null,
                           name = ?,
                           params = ?,
                           meta = ?,
                           is_active = 1,
                           updated_at = ?
                     where id = ?
                    """,
                    (owner_id, name, json.dumps(params), json.dumps(meta), now, model_id),
                )
                action = "updated"
            else:
                con.execute(
                    """
                    insert into model
                        (id, user_id, base_model_id, name, params, meta, updated_at, created_at, is_active)
                    values
                        (?, ?, null, ?, ?, ?, ?, ?, 1)
                    """,
                    (model_id, owner_id, name, json.dumps(params), json.dumps(meta), now, now),
                )
                action = "created"

            grant_exists = con.execute(
                """
                select id from access_grant
                 where resource_type = 'model'
                   and resource_id = ?
                   and principal_type = 'user'
                   and principal_id = '*'
                   and permission = 'read'
                """,
                (model_id,),
            ).fetchone()

            if not grant_exists:
                con.execute(
                    """
                    insert into access_grant
                        (id, resource_type, resource_id, principal_type, principal_id, permission, created_at)
                    values
                        (?, 'model', ?, 'user', '*', 'read', ?)
                    """,
                    (str(uuid.uuid4()), model_id, now),
                )

            print(f"{action}: {model_id} shared with all signed-in users")

        con.commit()
    finally:
        con.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default="openwebui-data/webui.db")
    parser.add_argument("--model", action="append", dest="models", default=[])
    parser.add_argument("--all-chat-models", action="store_true")
    parser.add_argument("--ollama-url", default="http://localhost:11434")
    args = parser.parse_args()

    db_path = Path(args.db).resolve()
    if not db_path.exists():
        raise SystemExit(f"Open WebUI database not found: {db_path}")

    if args.models:
        model_ids = args.models
    else:
        model_ids = fetch_ollama_chat_models(args.ollama_url)

    if not model_ids:
        raise SystemExit("No local Ollama chat models were found to share.")

    timestamp = time.strftime("%Y%m%d-%H%M%S")
    backup_path = db_path.with_name(f"{db_path.name}.share-models.{timestamp}.bak")

    backup_database(db_path, backup_path)
    print(f"Backed up Open WebUI database to {backup_path}")

    share_models(db_path, model_ids)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
