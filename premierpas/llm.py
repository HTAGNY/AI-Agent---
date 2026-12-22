"""Client Ollama minimal : réponses JSON conformes à un schéma, et vecteurs.

Adapté de `nextstep/llm/ollama_client.py`, avec deux ajouts : le schéma JSON
imposé au modèle et une température nulle pour des réponses reproductibles.
"""
import json
import os
import urllib.request
from typing import Any, Protocol

# Sous Windows, « localhost » essaie d'abord IPv6 et perd 2 s à chaque appel.
URL_DEFAUT = "http://127.0.0.1:11434"


class ErreurLLM(RuntimeError):
    """Ollama est injoignable ou sa réponse est inutilisable."""


class ClientLLM(Protocol):
    """Contrat attendu par le routeur et les skills. Les tests fournissent un faux client."""

    def generer_json(self, systeme: str, message: str, schema: dict[str, Any],
                     max_tokens: int = 300) -> str: ...


class ClientOllama:
    def __init__(self, modele: str | None = None, url: str | None = None, delai: float | None = None):
        self.modele = modele or os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
        self.modele_vecteurs = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
        self.url = (url or os.getenv("OLLAMA_BASE_URL", URL_DEFAUT)).rstrip("/")
        self.delai = delai or float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "60"))

    def generer_json(self, systeme: str, message: str, schema: dict[str, Any],
                     max_tokens: int = 300) -> str:
        reponse = self._appeler("/api/chat", {
            "model": self.modele,
            "stream": False,
            "format": schema,                                          # structure imposée
            "options": {"temperature": 0, "num_predict": max_tokens},  # stable et borné
            "messages": [
                {"role": "system", "content": systeme},
                {"role": "user", "content": message},
            ],
        })
        try:
            return reponse["message"]["content"]
        except (KeyError, TypeError) as erreur:
            raise ErreurLLM("Réponse d'Ollama sans contenu.") from erreur

    def probleme(self) -> str | None:
        """Vérifie en 3 s qu'Ollama répond et possède les modèles ; sinon, dit quoi faire."""
        try:
            with urllib.request.urlopen(self.url + "/api/tags", timeout=3) as reponse:
                noms = {m["name"].removesuffix(":latest") for m in json.loads(reponse.read())["models"]}
        except (OSError, ValueError, KeyError):
            return "Ollama ne répond pas : lance-le, puis recharge la page."
        absents = [m for m in (self.modele, self.modele_vecteurs) if m.removesuffix(":latest") not in noms]
        return f"Modèle absent. Dans un terminal : ollama pull {absents[0]}" if absents else None

    def vectoriser(self, textes: list[str]) -> list[list[float]]:
        reponse = self._appeler("/api/embed", {"model": self.modele_vecteurs, "input": textes})
        vecteurs = reponse.get("embeddings", [])
        if len(vecteurs) != len(textes):
            raise ErreurLLM("Nombre de vecteurs inattendu.")
        return vecteurs

    def _appeler(self, chemin: str, corps: dict[str, Any]) -> dict[str, Any]:
        requete = urllib.request.Request(
            self.url + chemin,
            data=json.dumps(corps).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(requete, timeout=self.delai) as reponse:
                return json.loads(reponse.read())
        except (OSError, ValueError) as erreur:
            raise ErreurLLM(f"Ollama ({corps['model']}) : {erreur}") from erreur
