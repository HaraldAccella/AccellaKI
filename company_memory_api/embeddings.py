"""Ollama embedding client used by the memory API."""

from __future__ import annotations

import httpx

from .settings import Settings


class EmbeddingError(RuntimeError):
    pass


class OllamaEmbeddingClient:
    def __init__(self, settings: Settings):
        self.base_url = settings.ollama_base_url.rstrip("/")
        self.model = settings.embedding_model

    def embed(self, text: str) -> list[float]:
        content = (text or "").strip()
        if not content:
            raise EmbeddingError("Cannot embed empty text.")

        errors: list[str] = []
        for path, payload in [
            ("/api/embeddings", {"model": self.model, "prompt": content}),
            ("/api/embed", {"model": self.model, "input": content}),
        ]:
            try:
                with httpx.Client(timeout=60) as client:
                    response = client.post(f"{self.base_url}{path}", json=payload)
                    response.raise_for_status()
                    data = response.json()
            except Exception as exc:  # pragma: no cover - depends on local Ollama
                errors.append(str(exc))
                continue

            if isinstance(data.get("embedding"), list):
                return [float(value) for value in data["embedding"]]
            embeddings = data.get("embeddings")
            if isinstance(embeddings, list) and embeddings and isinstance(embeddings[0], list):
                return [float(value) for value in embeddings[0]]
            errors.append(f"{path} did not return an embedding.")

        raise EmbeddingError("; ".join(errors))

    def health(self) -> dict[str, object]:
        try:
            with httpx.Client(timeout=10) as client:
                response = client.get(f"{self.base_url}/api/tags")
                response.raise_for_status()
            return {"ok": True, "model": self.model, "base_url": self.base_url}
        except Exception as exc:  # pragma: no cover - depends on local Ollama
            return {"ok": False, "model": self.model, "base_url": self.base_url, "detail": str(exc)}
