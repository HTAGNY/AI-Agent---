"""Configuration and connectivity check for a local Ollama instance.

This module never sends user data. It only checks the local /api/tags endpoint.
"""
from dataclasses import dataclass
import os
import urllib.request
import json

@dataclass(frozen=True)
class OllamaConfig:
    base_url: str = "http://localhost:11434"
    model: str = "qwen2.5:3b"
    timeout_seconds: float = 180.0

    @classmethod
    def from_env(cls):
        return cls(
            base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/"),
            model=os.getenv("OLLAMA_MODEL", "qwen2.5:3b"),
            timeout_seconds=float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "180")),
        )

def check_ollama(config: OllamaConfig | None = None) -> dict:
    config = config or OllamaConfig.from_env()
    url = config.base_url + "/api/tags"
    try:
        with urllib.request.urlopen(url, timeout=config.timeout_seconds) as response:
            payload = json.loads(response.read().decode("utf-8"))
        names = [item.get("name", "") for item in payload.get("models", [])]
        return {"available": True, "base_url": config.base_url,
                "configured_model": config.model, "model_present": config.model in names,
                "installed_models": names}
    except Exception as exc:
        return {"available": False, "base_url": config.base_url,
                "configured_model": config.model, "model_present": False,
                "error": str(exc)}
