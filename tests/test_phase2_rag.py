import json
from pathlib import Path
from nextstep.config.identity import APP_NAME, TARGET_AUDIENCE, SYSTEM_PROMPT
from nextstep.knowledge.chunker import chunk_text
from nextstep.knowledge.vector_store import SQLiteVectorStore
from nextstep.knowledge.ingest import ingest_documents
from nextstep.knowledge.rag import RAGService

class FakeClient:
    def __init__(self): self.generated_prompt=""
    def embed(self, texts, model=None):
        # Deterministic two-dimensional vectors for unit tests only.
        return [[float(len(t)), float(sum(map(ord,t)) % 97 + 1)] for t in texts]
    def generate(self, prompt, system, model=None):
        self.generated_prompt=prompt
        assert APP_NAME in system and TARGET_AUDIENCE in system
        return "Réponse de test fondée sur les documents."

def test_identity_is_centralized():
    assert APP_NAME == "NEXT STEP"
    assert "18 à 25 ans" in SYSTEM_PROMPT

def test_chunker_splits_long_text():
    chunks=chunk_text("A"*1500, max_chars=500)
    assert len(chunks) == 3
    assert all(len(c) <= 500 for c in chunks)

def test_vector_store_search(tmp_path):
    store=SQLiteVectorStore(tmp_path/"vectors.sqlite3")
    store.upsert([{"id":"1","source_id":"s1","title":"Titre","organisation":"Org","url":"https://example.org","text":"Texte","embedding":[1.0,0.0]}])
    result=store.search([1.0,0.0],1)
    assert result[0]["title"] == "Titre"
    assert result[0]["score"] == 1.0

def test_ingestion_and_rag_answer(tmp_path):
    docs=tmp_path/"docs"; docs.mkdir()
    doc={"id":"demo","title":"Aide test","organisation":"Source officielle","url":"https://example.org/aide","content":"Un jeune peut demander un accompagnement auprès d'un conseiller."}
    (docs/"demo.json").write_text(json.dumps(doc),encoding="utf-8")
    client=FakeClient(); store=SQLiteVectorStore(tmp_path/"db.sqlite3")
    result=ingest_documents(client,store,docs)
    assert result["documents"] == 1 and result["chunks_upserted"] == 1
    service=RAGService(client,store,min_score=-1.0)
    answer,sources=service.answer("Comment obtenir un accompagnement ?")
    assert "Réponse de test" in answer
    assert sources and sources[0].url == "https://example.org/aide"
    assert "DOCUMENTS RETROUVÉS" in client.generated_prompt

def test_empty_store_does_not_invent(tmp_path):
    client=FakeClient(); store=SQLiteVectorStore(tmp_path/"empty.sqlite3")
    service=RAGService(client,store)
    answer,sources=service.answer("Question sans document")
    assert "ne pas inventer" in answer
    assert sources == []


def test_domain_filter_keeps_employment_sources_only(tmp_path):
    store = SQLiteVectorStore(tmp_path / "domain.sqlite3")
    store.upsert([
        {"id": "1", "source_id": "francetravail_first_job", "title": "Conseils emploi",
         "organisation": "France Travail", "url": "https://example.org/job",
         "text": "Préparer son CV et sa recherche d'alternance", "embedding": [1.0, 0.0]},
        {"id": "2", "source_id": "france_services_support", "title": "Aide administrative",
         "organisation": "France Services", "url": "https://example.org/admin",
         "text": "Accompagnement aux démarches administratives", "embedding": [0.99, 0.01]},
    ])
    class DomainClient(FakeClient):
        def embed(self, texts, model=None):
            return [[1.0, 0.0] for _ in texts]
    service = RAGService(DomainClient(), store, min_score=0.0)
    results = service.retrieve("préparer une alternance", domain="employment")
    assert results
    assert all(item["source_id"] == "francetravail_first_job" for item in results)


def test_rag_prompt_requests_sources_only_at_the_end(tmp_path):
    store = SQLiteVectorStore(tmp_path / "citations.sqlite3")
    store.upsert([{"id": "1", "source_id": "francetravail_first_job",
                   "title": "Conseils emploi", "organisation": "France Travail",
                   "url": "https://example.org/job", "text": "Adapter son CV à l'offre.",
                   "embedding": [1.0, 0.0]}])
    client = FakeClient()
    service = RAGService(client, store, min_score=0.0)
    service.answer("Comment préparer mon CV ?", domain="employment")
    assert "Document : Conseils emploi" in client.generated_prompt
    assert "[Source 1]" not in client.generated_prompt
    assert "N’insère aucune citation" in client.generated_prompt
    assert "à la toute fin de la réponse" in client.generated_prompt


def test_generated_inline_citations_and_bibliography_are_removed():
    from nextstep.knowledge.rag import _clean_generated_answer
    answer = (
        "Conseil utile [Source 1].\n\n"
        "Selon [Voir Source 2], une autre étape est nécessaire.\n\n"
        "Sources consultées :\n- Source 1 — https://example.org"
    )
    cleaned = _clean_generated_answer(answer)
    assert cleaned == "Conseil utile.\n\nune autre étape est nécessaire."


def test_generated_sources_heading_variants_are_removed():
    from nextstep.knowledge.rag import _clean_generated_answer
    for heading in ("Sources utilisées :", "Sources consultées :", "Bibliographie :", "Références :"):
        assert _clean_generated_answer(f"Réponse utile.\n\n{heading}\n- lien") == "Réponse utile."


def test_direct_rag_call_auto_detects_employment_domain(tmp_path):
    from nextstep.agent.router import detect_intent
    assert detect_intent("Comment préparer ma recherche d'alternance dans la Data et l'IA ?") == "employment"


def test_direct_rag_call_auto_detects_moving_domain(tmp_path):
    from nextstep.agent.router import detect_intent
    assert detect_intent("Quelles démarches effectuer après un déménagement ?") == "administrative"


def test_moving_document_is_in_administrative_allowlist():
    from nextstep.knowledge.retriever import allowed_source_ids
    assert "service_public_moving" in allowed_source_ids("administrative")
    assert "service_public_moving" not in allowed_source_ids("employment")


def test_employment_allowlist_excludes_admin_and_cej_sources():
    from nextstep.knowledge.retriever import allowed_source_ids
    allowed = allowed_source_ids("employment")
    assert "francetravail_first_job" in allowed
    assert "francetravail_first_job_method" in allowed
    assert "france_services_support" not in allowed
    assert "cej_youth_support" not in allowed


def test_retrieve_without_explicit_domain_uses_detected_domain(tmp_path):
    store = SQLiteVectorStore(tmp_path / "auto-domain.sqlite3")
    store.upsert([
        {"id": "job", "source_id": "francetravail_first_job", "title": "Conseils alternance",
         "organisation": "France Travail", "url": "https://example.org/job",
         "text": "Préparer une recherche d'alternance et adapter son CV.", "embedding": [1.0, 0.0]},
        {"id": "admin", "source_id": "france_services_support", "title": "Démarches administratives",
         "organisation": "France Services", "url": "https://example.org/admin",
         "text": "Accompagnement aux démarches administratives.", "embedding": [1.0, 0.0]},
    ])
    class FixedEmbeddingClient(FakeClient):
        def embed(self, texts, model=None):
            return [[1.0, 0.0] for _ in texts]
    results = RAGService(FixedEmbeddingClient(), store, min_score=0.0).retrieve(
        "Comment préparer ma recherche d'alternance ?")
    assert results
    assert all(item["source_id"] == "francetravail_first_job" for item in results)


def test_unrelated_semantic_candidate_is_rejected_without_shared_topic_terms(tmp_path):
    store = SQLiteVectorStore(tmp_path / "no-topic-overlap.sqlite3")
    store.upsert([{
        "id": "cej", "source_id": "cej_youth_support", "title": "Contrat d'engagement jeune",
        "organisation": "1 jeune 1 solution", "url": "https://example.org/cej",
        "text": "Accompagnement des jeunes vers l'emploi et la formation.",
        "embedding": [1.0, 0.0],
    }])
    class SameVectorClient(FakeClient):
        def embed(self, texts, model=None):
            return [[1.0, 0.0] for _ in texts]
    service = RAGService(SameVectorClient(), store, min_score=0.0)
    results = service.retrieve("Quel est le montant exact de la bourse étudiante 2027-2028 ?")
    assert results == []


def test_relevant_moving_passage_survives_lexical_gate(tmp_path):
    store = SQLiteVectorStore(tmp_path / "moving-relevance.sqlite3")
    store.upsert([{
        "id": "moving", "source_id": "service_public_moving", "title": "Je déménage en France",
        "organisation": "Service-Public.fr", "url": "https://example.org/moving",
        "text": "Après un déménagement, signalez votre nouvelle adresse aux organismes concernés.",
        "embedding": [1.0, 0.0],
    }])
    class SameVectorClient(FakeClient):
        def embed(self, texts, model=None):
            return [[1.0, 0.0] for _ in texts]
    service = RAGService(SameVectorClient(), store, min_score=0.0)
    results = service.retrieve("Quelles démarches effectuer après un déménagement lorsqu'on est étudiant ?")
    assert len(results) == 1
    assert results[0]["source_id"] == "service_public_moving"


def test_generated_source_attributions_are_removed_from_body():
    from nextstep.knowledge.rag import _clean_generated_answer
    answer = (
        "Selon France Travail, clarifiez votre projet professionnel. "
        "France Travail recommande de recenser vos compétences. "
        "Vous pouvez contacter la CAF si vous percevez une aide. "
        "Pour plus de détails, consultez la fiche officielle : https://example.org/aide"
    )
    cleaned = _clean_generated_answer(answer)
    assert "Selon France Travail" not in cleaned
    assert "France Travail recommande" not in cleaned
    assert "https://" not in cleaned
    assert "CAF" in cleaned


def test_generated_recommendation_to_consult_source_is_removed():
    from nextstep.knowledge.rag import _clean_generated_answer
    answer = (
        "Préparez vos documents avant la démarche. "
        "Pour plus de détails, je vous recommande de consulter la fiche officielle Service-Public.fr."
    )
    cleaned = _clean_generated_answer(answer)
    assert cleaned == "Préparez vos documents avant la démarche."
