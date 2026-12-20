"""Domain-aware RAG adapter with a safe catalogue fallback."""
from __future__ import annotations
import os
import urllib.request
from typing import Any

from nextstep.knowledge.rag import RAGService
from nextstep.knowledge.retriever import search_sources
from nextstep.llm.ollama_config import OllamaConfig


def _ollama_is_reachable() -> bool:
    config = OllamaConfig.from_env()
    try:
        with urllib.request.urlopen(config.base_url + "/api/tags", timeout=1.5):
            return True
    except Exception:
        return False


def build_profile_context(profile: Any) -> str:
    fields = []
    for label, value in (
        ("situation", profile.current_status or profile.situation),
        ("formation", profile.education_level),
        ("secteur visé", profile.target_sector),
        ("contrat recherché", profile.preferred_contract),
        ("région", profile.location_region),
    ):
        if value:
            fields.append(f"{label}: {value}")
    if profile.goals:
        fields.append("objectifs: " + ", ".join(profile.goals[:5]))
    if profile.skills:
        fields.append("compétences: " + ", ".join(profile.skills[:12]))
    return "; ".join(fields)


def get_grounded_guidance(question: str, profile: Any, domain: str, fallback_query: str = "") -> tuple[str | None, list]:
    """Return a grounded answer when local RAG is available, plus trusted source refs.

    If Ollama, the embedding model, or the local index is unavailable, the caller
    keeps its deterministic domain guidance and receives catalogue links instead.
    """
    sources = search_sources(fallback_query or question, limit=6, domain=domain)
    if os.getenv("NEXTSTEP_LIVE_RAG", "true").lower() not in {"1", "true", "yes", "on"}:
        return None, sources
    if not _ollama_is_reachable():
        return None, sources
    try:
        profile_context = build_profile_context(profile)
        retrieval_query = " ".join(part for part in (question, domain) if part)
        answer, rag_sources = RAGService().answer(
            question,
            domain=domain,
            profile_context=profile_context,
            retrieval_query=retrieval_query,
        )
        if rag_sources:
            return answer, rag_sources
    except Exception:
        # Fail closed: never block the user's guidance when local RAG is unavailable.
        pass
    return None, sources
