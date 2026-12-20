# Architecture NEXT STEP — Phase 1

## Objectif
Remplacer le déroulement monolithique du MVP 0.1.0 par un workflow explicite, observable et extensible avec LangGraph. Le modèle reste local via Ollama ; cette phase prépare sa configuration et son contrôle de disponibilité. L'appel de génération Qwen sera branché en phase 3, après validation du workflow et des contrats de données.

## Graphe d'orchestration
1. `classify` : détection de l'intention.
2. Routage conditionnel : demande inconnue → `clarify` ; sinon → `prepare_context`.
3. `prepare_context` : conservation du profil minimal utile.
4. `select_skill` : sélection dans une registry allow-list.
5. Routage conditionnel : skill autorisé → `run_skill` ; sinon → `clarify`.
6. `run_skill` : exécution du skill et production d'une réponse structurée.
7. `clarify` : question de précision si le besoin est hors périmètre ou ambigu.

```mermaid
flowchart TD
    A[UserRequest] --> B[classify]
    B -->|unknown| C[clarify]
    B -->|known intent| D[prepare_context]
    D --> E[select_skill]
    E -->|registered skill| F[run_skill]
    E -->|not registered| C
    F --> G[AgentResponse]
    C --> G
```

## Découpage des responsabilités
- `agent/graph.py` : nœuds, transitions et compilation du graphe.
- `agent/state_schema.py` : contrat de l'état partagé.
- `agent/registry.py` : registre fermé des compétences.
- `agent/harness.py` : façade stable pour la CLI, l'UI et les tests.
- `llm/ollama_config.py` : configuration locale et contrôle `/api/tags`, sans transmettre de données utilisateur.

## Choix de conception
- Les intentions et skills restent séparés : le routeur propose une intention, la registry décide si un skill existe.
- Le graphe ne peut appeler que les quatre skills enregistrés.
- Une demande inconnue suit une branche de clarification, pas une exécution arbitraire.
- L'interface publique `AgentHarness.run()` est conservée pour limiter les régressions.
- Un fallback déterministe permet de lancer les tests dans un environnement où LangGraph n'est pas encore installé ; l'installation standard doit activer le moteur LangGraph.

## Configuration Ollama
Variables dans `.env.example` :
- `OLLAMA_BASE_URL` : `http://localhost:11434`
- `OLLAMA_MODEL` : `qwen2.5:3b` (modifiable selon le modèle installé)
- `OLLAMA_TIMEOUT_SECONDS` : délai de contrôle de disponibilité.

Le contrôle de disponibilité consulte uniquement `GET /api/tags`. Il ne lance pas encore de génération. Le branchement de Qwen aux nœuds de décision/rédaction est prévu en phase 3, avec validation de sortie et stratégie de repli.

## Limites restantes
Le routeur est encore déterministe et lexical. Le graphe n'est pas encore un système multi-agent autonome : les quatre skills sont des modules métier orchestrés. Le RAG approfondi, les appels LLM, l'évaluation de factualité et les tests de sécurité avancés restent des phases ultérieures.
