"""Domain-aware retrieval and grounded answer generation for NEXT STEP."""
from __future__ import annotations

import os
import re
import unicodedata

from nextstep.knowledge.retriever import allowed_source_ids
from nextstep.agent.router import detect_intent
from nextstep.knowledge.vector_store import SQLiteVectorStore
from nextstep.llm.ollama_client import OllamaClient
from nextstep.models import Source


NO_EVIDENCE = (
    "Je n'ai pas trouvé d'information suffisamment pertinente dans la base documentaire actuelle. "
    "Je préfère ne pas inventer de réponse. Tu peux préciser ta demande ou consulter directement "
    "un organisme officiel."
)


_STOPWORDS = {
    "avec", "dans", "pour", "comment", "quelles", "quelle", "quel", "quels",
    "est", "sont", "faire", "effectuer", "de", "le", "la", "et", "apres", "lorsqu", "lorsque", "etre",
    "vous", "votre", "mon", "ma", "mes", "les", "des", "une", "aux", "sur",
    "par", "que", "qui", "quoi", "dans", "chez", "son", "ses", "leur", "leurs",
    "peut", "dois", "doit", "avoir", "annee", "ans", "2027", "2028", "jeune", "jeunes",
}


def _tokens(value: str) -> set[str]:
    value = unicodedata.normalize("NFKD", value.lower())
    value = "".join(c for c in value if not unicodedata.combining(c))
    return {t for t in re.findall(r"[a-z0-9]+", value)
            if len(t) > 1 and t not in _STOPWORDS}


def _clean_generated_answer(answer: str) -> str:
    """Remove model-generated source lists and inline source markers.

    Canonical references are rendered by the CLI/UI from the retrieved Source
    objects, so the model must not duplicate them inside the answer.
    """
    cleaned = answer.strip()
    headings = r"(?:\*\*)?(?:Sources? (?:réellement )?(?:consultées?|utilisées?)|Bibliographie|Références)(?:\*\*)?"
    cleaned = re.sub(r"\n\s*" + headings + r"\s*:.*$", "", cleaned,
                     flags=re.IGNORECASE | re.DOTALL)
    marker = r"\[\s*(?:voir\s+)?sources?\s*\d+(?:\s*(?:,|et|&)\s*\d+)*\s*\]"
    cleaned = re.sub(r"\b(?:selon|d'après)\s+" + marker + r"\s*,?\s*", "", cleaned,
                     flags=re.IGNORECASE)
    cleaned = re.sub(marker, "", cleaned, flags=re.IGNORECASE)

    # The source list is rendered by the CLI/UI. Remove model-generated source
    # attribution and generic "go read this source" sentences from the answer,
    # while preserving organisations that are actual steps (CAF, impôts, etc.).
    attribution_patterns = (
        r"\b(?:selon|d'après)\s+(?:France Travail|Service-Public(?:\.fr)?|France Services|[A-ZÀ-ÖØ-Þ][\wÀ-ÿ .’'-]{2,40}),?",
        r"\b(?:France Travail|Service-Public(?:\.fr)?|France Services)\s+(?:recommande|conseille|suggère|indique|précise|souligne)\b[^.!?]*[.!?]?",
        r"\b(?:comme|vu les)\s+(?:recommandé|indiqué|conseillé|suggéré)\b[^.!?]*[.!?]?",
        r"\b(?:basé|basée|fondé|fondée|appuyé|appuyée)\s+sur\s+(?:les\s+)?(?:documents|informations|extraits)\s+(?:fournis|fournies|présents|disponibles)[^:,.!?]*[:,]?",
        r"\b(?:pour|afin d'obtenir)\s+(?:plus de détails|plus d'informations|des informations détaillées)[^!?]*(?:[!?]|$)",
        r"\b(?:pour toutes ces démarches|pour plus de détails)[^!?]*(?:téléservice|fiche officielle|site officiel)[^!?]*(?:[!?]|$)",
    )
    for pattern in attribution_patterns:
        cleaned = re.sub(pattern, "", cleaned, flags=re.IGNORECASE)

    # Remove generic source-promotion sentences and bare URLs from the body.
    cleaned = re.sub(
        r"(?:Pour|Pour obtenir|Pour plus)\s+(?:de détails|d'informations|de plus amples informations)[^!?]*(?:consulter|consultez|visiter|rendez-vous)[^!?]*[!?]?",
        "", cleaned, flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"https?://\S+", "", cleaned)
    # Remove dangling link-introduction fragments left by malformed model output.
    cleaned = re.sub(r"\[[^\]]*$", "", cleaned)
    cleaned = re.sub(r"\b(?:accessible ici|consultez ici|voir ici)\s*:?", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r"\s+([,.;:!?])", r"\1", cleaned)
    cleaned = re.sub(r"\n[ \t]*\n[ \t]*\n+", "\n\n", cleaned)
    return cleaned.strip()


class RAGService:
    def __init__(self, client: OllamaClient | None = None,
                 store: SQLiteVectorStore | None = None,
                 top_k: int = 4, min_score: float = 0.20,
                 min_lexical_score: float = 0.12):
        self.client = client or OllamaClient()
        self.store = store or SQLiteVectorStore(
            os.getenv("NEXTSTEP_DB_PATH", "nextstep/data/knowledge.sqlite3")
        )
        self.top_k = top_k
        self.min_score = min_score
        self.min_lexical_score = min_lexical_score

    def retrieve(self, question: str, domain: str = "general") -> list[dict]:
        if domain == "general":
            detected = detect_intent(question)
            if detected != "unknown":
                domain = detected
        vector = self.client.embed([f"query: {question}"])[0]
        allowed = allowed_source_ids(domain)
        # Retrieve a wider candidate set before applying domain and lexical relevance.
        candidates = self.store.search(vector, max(self.top_k * 4, self.top_k))
        query_terms = _tokens(question)
        ranked = []
        for item in candidates:
            if allowed is not None and item["source_id"] not in allowed:
                continue
            if item["score"] < self.min_score:
                continue
            passage_terms = _tokens(item["title"] + " " + item["text"])
            lexical = len(query_terms & passage_terms) / max(1, len(query_terms))
            # A semantic match alone is not enough: small local corpora often return
            # plausible but unrelated passages (e.g. CEJ pages for a scholarship amount).
            # Require at least one meaningful shared topic term before generation.
            if not query_terms or lexical < self.min_lexical_score:
                continue
            item = dict(item)
            item["lexical_score"] = lexical
            item["ranking_score"] = 0.65 * item["score"] + 0.35 * lexical
            ranked.append(item)
        ranked.sort(key=lambda x: (-x["ranking_score"], -x["score"]))
        return ranked[:self.top_k]

    def answer(self, question: str, domain: str = "general",
               profile_context: str = "", retrieval_query: str | None = None
               ) -> tuple[str, list[Source]]:
        # Infer a domain for direct CLI/API calls that do not provide one.
        # A skill-provided domain always takes precedence.
        if domain == "general":
            detected = detect_intent(question)
            if detected != "unknown":
                domain = detected
        # Profile data personalizes the wording only; it must not distort which
        # evidence is retrieved for the user's actual question.
        passages = self.retrieve(retrieval_query or question, domain=domain)
        if not passages:
            return NO_EVIDENCE, []

        context = "\n\n".join(
            f"Document : {p['title']} — {p['organisation']}\n"
            f"Extrait : {p['text']}"
            for p in passages
        )
        prompt = (
            f"Domaine de la demande : {domain}\n"
            f"Contexte de profil volontairement fourni : {profile_context or 'non renseigné'}\n"
            f"Question du jeune : {question}\n\nDOCUMENTS RETROUVÉS :\n{context}\n\n"
            "Réponds en français, de façon concrète, structurée et adaptée au domaine. "
            "N’utilise que les informations explicitement présentes dans les extraits. "
            "Ne transforme pas une possibilité conditionnelle en obligation générale. "
            "N’ajoute aucun organisme, délai, justificatif ou procédure absent des extraits. "
            "Si les extraits ne permettent pas de répondre précisément, indique la limite et oriente vers la fiche officielle. "
            "Pour les faits administratifs, financiers ou réglementaires, appuie-toi uniquement "
            "sur les extraits ci-dessus. N'utilise pas une source si son contenu ne répond pas "
            "à la question. N’insère aucune citation, aucun numéro de source, aucune URL "
            "et aucune référence bibliographique dans le corps de la réponse. "
            "L’application affichera les sources pertinentes dans une section distincte "
            "à la toute fin de la réponse. "
            "Utilise le profil uniquement pour personnaliser les étapes, jamais pour déduire "
            "une éligibilité. Distingue les faits établis des conseils généraux. Si les documents "
            "ne suffisent pas, dis-le clairement et ne complète pas avec des faits supposés. "
            "Ne demande jamais de données sensibles."
        )
        from nextstep.config.identity import SYSTEM_PROMPT
        response = self.client.generate(prompt, SYSTEM_PROMPT)
        response = _clean_generated_answer(response)

        sources: list[Source] = []
        seen: set[str] = set()
        for passage in passages:
            if passage["url"] not in seen:
                sources.append(Source(
                    title=passage["title"], organisation=passage["organisation"],
                    url=passage["url"],
                    purpose="Passage récupéré dans la base documentaire",
                ))
                seen.add(passage["url"])
        return response, sources
