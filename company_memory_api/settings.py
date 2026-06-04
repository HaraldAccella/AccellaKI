"""Runtime settings for the local Company Memory API."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def load_env_file(path: Path | None = None) -> None:
    """Load a simple .env file without overriding existing process env."""

    env_path = path or PROJECT_ROOT / ".env"
    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


load_env_file()


@dataclass(frozen=True)
class Settings:
    api_key: str = os.getenv("COMPANY_MEMORY_API_KEY", "")
    admin_api_key: str = os.getenv("COMPANY_MEMORY_ADMIN_API_KEY", os.getenv("COMPANY_MEMORY_API_KEY", ""))
    database_url: str = os.getenv(
        "COMPANY_MEMORY_DATABASE_URL",
        "postgresql+psycopg://company_memory:company_memory_local_change_me@127.0.0.1:5433/company_memory?connect_timeout=3",
    )
    ollama_base_url: str = os.getenv("COMPANY_MEMORY_OLLAMA_BASE_URL", os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"))
    embedding_model: str = os.getenv("COMPANY_MEMORY_EMBEDDING_MODEL", "nomic-embed-text")
    embedding_dimensions: int = int(os.getenv("COMPANY_MEMORY_EMBEDDING_DIMENSIONS", "768"))
    approved_knowledge_dir: Path = Path(
        os.getenv("COMPANY_MEMORY_APPROVED_KNOWLEDGE_DIR", str(PROJECT_ROOT / "memory" / "approved_knowledge"))
    )
    api_host: str = os.getenv("COMPANY_MEMORY_API_HOST", "127.0.0.1")
    api_port: int = int(os.getenv("COMPANY_MEMORY_API_PORT", "8010"))
    max_search_rows: int = int(os.getenv("COMPANY_MEMORY_MAX_SEARCH_ROWS", "250"))


def get_settings() -> Settings:
    return Settings()
