"""Minimal Ollama HTTP client; uses only the Python standard library."""
from __future__ import annotations
import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from nextstep.llm.ollama_config import OllamaConfig

@dataclass
class OllamaClient:
    config: OllamaConfig | None = None
    embedding_model: str = "nomic-embed-text"

    def __post_init__(self):
        if self.config is None:
            self.config = OllamaConfig.from_env()

    def _post(self, path: str, payload: dict) -> dict:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            self.config.base_url + path, data=data,
            headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=max(self.config.timeout_seconds, 180)) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Impossible de contacter Ollama ({self.config.base_url}) : {exc}") from exc

    def embed(self, texts: list[str], model: str | None = None) -> list[list[float]]:
        if not texts:
            return []
        result = self._post("/api/embed", {"model": model or self.embedding_model, "input": texts})
        vectors = result.get("embeddings")
        if not isinstance(vectors, list) or len(vectors) != len(texts):
            raise RuntimeError("Réponse d'embedding Ollama invalide ou incomplète.")
        return vectors

    def generate(self, prompt: str, system: str, model: str | None = None) -> str:
        result = self._post("/api/chat", {
            "model": model or self.config.model,
            "stream": False,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
        })
        message = result.get("message", {}).get("content", "")
        if not message:
            raise RuntimeError("Ollama n'a retourné aucun contenu.")
        return message.strip()
