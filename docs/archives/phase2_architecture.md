# NEXT STEP — Phase 2 : base documentaire et RAG

## Objectif

Ajouter une première chaîne RAG locale : documents JSON validés, découpage en passages, embeddings via Ollama (`nomic-embed-text`), stockage SQLite local, recherche par similarité cosinus et génération via Ollama (`qwen2.5:3b`) avec un prompt système centralisé.

## Identité applicative

`nextstep/config/identity.py` est la source de vérité pour le nom, la description, le public cible, les domaines d'intervention et les consignes système. NEXT STEP est un assistant d'accompagnement principalement destiné aux jeunes de 18 à 25 ans. Il ne représente aucun organisme public et ne décide pas de l'éligibilité aux aides.

## Flux RAG

1. Les documents JSON de `nextstep/knowledge/documents/` contiennent un résumé éditorial, le titre, l'organisation et l'URL de la source officielle.
2. `chunker.py` découpe le texte en passages.
3. `ollama_client.py` demande les embeddings à `/api/embed`.
4. `vector_store.py` conserve les vecteurs et métadonnées dans SQLite.
5. `rag.py` récupère les passages pertinents et demande une réponse à `/api/chat` en imposant l'utilisation du contexte et la transparence en cas d'information manquante.

## Commandes

Depuis la racine du dépôt, avec l'environnement virtuel activé :

```powershell
python -m nextstep.scripts.ingest_knowledge
python -c "from nextstep.knowledge.rag import RAGService; answer, sources = RAGService().answer('Comment trouver un premier emploi ?'); print(answer); [print(s.title, s.url) for s in sources]"
python -m pytest -q
```

## Limites de cette version

- Les documents inclus sont des synthèses de démarrage, pas une copie exhaustive des sites officiels.
- Les conditions des dispositifs évoluent : vérifier la page officielle au moment de l'utilisation.
- Le score cosinus et le seuil doivent être évalués sur un jeu de questions représentatif.
- L'intégration RAG dans le workflow conversationnel LangGraph et l'interface Streamlit sera finalisée lors de la phase d'intégration.
- Les tests automatisés utilisent un faux client Ollama ; ils ne prouvent pas à eux seuls la qualité des embeddings ni des réponses réelles.
