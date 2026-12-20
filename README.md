# NEXT STEP — Assistant d'autonomie des 18–25 ans
Projet 1 — Domain Specific Agent Harness | Version 0.10.2 | France | 20/12/2026

NEXT STEP accompagne les jeunes adultes dans leurs démarches administratives et leur insertion professionnelle : explications, orientation vers des sources officielles, préparation de candidatures et plan d'action.

**Prototype académique uniquement.** Il ne remplace pas un organisme public ou un professionnel, ne garantit aucune éligibilité et ne soumet aucune démarche officielle. Ne jamais saisir de mot de passe, numéro de sécurité sociale, coordonnées bancaires ou pièce d'identité.

## MVP
- 4 skills : démarches administratives, candidature, aides sociales, plan d'action.
- Agent Harness LangGraph : graphe à transitions conditionnelles, registre fermé des skills, contexte profil et traces JSONL.
- Catalogue de sources officielles et recherche locale par mots-clés.
- Guardrails : allow-list, validation, budget d'appels.
- Interface Streamlit et CLI.
- SQLite pour le profil et le suivi des actions, 20 scénarios annotés, baseline, métriques de routage.
- Auditeur final indépendant : ACCEPTED / REJECTED avec motifs.

## Installation
Python 3.11+ recommandé.
```bash
python -m venv .venv
# Windows PowerShell : .venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest -q
streamlit run nextstep/ui/app.py
python -m nextstep.evaluation.run_evaluation
python -m nextstep.scripts.audit_release
```
Le workflow utilise LangGraph après installation des dépendances. Ollama local est configuré via `.env`; la génération Qwen est disponible via le service RAG de la phase 2. Un fallback déterministe maintient la compatibilité des tests sans LangGraph.

## Structure
`nextstep/agent` orchestration et traces ; `skills` compétences ; `knowledge` sources ; `guardrails` contrôles ; `evaluation` scénarios, baseline et audit ; `ui` interface ; `docs` documentation et recherche ; `tests` tests automatisés.

## Phase 5 — Suivi des actions (v0.6.0)

Les étapes proposées par l'assistant peuvent être enregistrées explicitement dans « Mon suivi d'actions ». Le jeune peut ensuite cocher les actions terminées. Le stockage est local à SQLite et isolé par session. Voir `docs/PHASE5_ACTION_TRACKER.md`.

## Limites de cette version
Le catalogue inclus est un index de liens et de métadonnées, pas une copie intégrale des pages. La pertinence de recherche locale n'est pas une preuve du contenu actuel. Les résultats d'évaluation doivent être générés localement ; ne pas inventer de métriques. Les API France Travail peuvent exiger un accès préalable. Avant production : revue humaine métier, RGPD, sécurité, accessibilité et vérification des sources.


## Phase 2 — Base documentaire RAG (v0.3.0)

La phase 2 ajoute une identité centralisée, une ingestion documentaire locale, des embeddings Ollama (`nomic-embed-text`), un index SQLite et un service RAG qui génère avec Qwen en citant les sources retrouvées.

Après installation des dépendances et démarrage d'Ollama :

```powershell
python -m nextstep.scripts.ingest_knowledge
python -m pytest -q
```

Les synthèses de démarrage et leurs URL officielles sont disponibles dans `nextstep/knowledge/documents/`. Elles doivent être vérifiées à nouveau avant toute utilisation réelle.

## Phase 3 — Profil et accompagnement personnalisé (v0.4.0)

La phase 3 ajoute un profil facultatif (situation, formation, secteur, contrat, région, objectifs et compétences), sa persistance locale par session, une fusion qui évite d'effacer les informations lorsqu'un champ est laissé vide, et des demandes de précision adaptées au domaine. L'interface Streamlit utilise un identifiant de session distinct.

Le délai d'attente Ollama par défaut est fixé à 180 secondes pour tenir compte des générations sur CPU. Il peut être ajusté avec `OLLAMA_TIMEOUT_SECONDS`.

```powershell
python -m pytest -q
streamlit run nextstep/ui/app.py
```

Les skills sont à ce stade des handlers déterministes spécialisés. Les agents LLM autonomes, l'intégration RAG systématique dans chaque skill, le chiffrement des profils et une mémoire conversationnelle complète restent des étapes ultérieures.

## Améliorations RAG — v0.7.0
La récupération documentaire est maintenant filtrée selon le domaine (administratif, emploi, social, planification). Les passages sont classés en combinant similarité vectorielle et recouvrement lexical. Les informations de profil servent à personnaliser la réponse, mais ne sont plus ajoutées à la requête de recherche documentaire. Les références sont demandées dans le corps de la réponse et la liste des sources est affichée séparément par l'interface.

Après mise à jour, relancer l'ingestion si nécessaire :

```powershell
python -m nextstep.scripts.ingest_knowledge
python -m pytest -q
```

La qualité des réponses doit ensuite être vérifiée avec le modèle Qwen local : les tests automatisés ne remplacent pas cette validation.


## Correctifs RAG — v0.8.0
Le CLI déduit maintenant le domaine de la question lorsqu'il n'est pas fourni, afin d'éviter de mélanger les sources administratives et professionnelles. Une fiche Service-Public.fr dédiée au déménagement a été ajoutée. Après installation, réindexer les documents avec `python -m nextstep.scripts.ingest_knowledge`, puis vérifier les réponses avec les questions de test.


## Correctif 0.10.1 — Présentation des sources
Les réponses générées sont nettoyées après génération pour retirer les attributions éditoriales aux sources, les URL et les invitations génériques à consulter une fiche. Les organismes qui constituent de véritables étapes administratives (par exemple la CAF ou les impôts) restent autorisés dans le corps de la réponse. Les références documentaires sont affichées séparément par le CLI et l'interface.


## Correctif 0.10.2 — Cohérence des consignes et nettoyage RAG
Le prompt système centralisé ne demande plus de citer les titres et URL dans le corps de la réponse : cette ancienne consigne contredisait le prompt RAG. Le nettoyage post-génération couvre également les introductions du type « basé sur les documents fournis par… » et les invitations génériques vers une fiche officielle, y compris les liens mal formés. Les tests de non-régression couvrent ces formulations.

## Extension documentaire — v0.10.3

Cette version ajoute neuf synthèses documentaires fondées sur des pages institutionnelles : bourse sur critères sociaux, DSE, panorama des aides étudiantes, aide au logement étudiant, aides aux apprentis, Mobili-Jeune, alternance, recherche du premier emploi et Contrat d’engagement jeune. Les sources sont également référencées dans `nextstep/knowledge/catalog.json` et intégrées aux filtres de domaines du retriever.

Les fichiers JSON sont des synthèses de travail et non des copies intégrales des pages officielles. Chaque fiche comporte une URL et une date de vérification (`checked_on`). Les montants, calendriers et critères évoluent : l’assistant doit renvoyer vers la page officielle et éviter de présenter une estimation comme une décision d’éligibilité.

Après extraction de l’archive et installation des dépendances, réindexer les documents avec Ollama disponible :

```powershell
python -m nextstep.scripts.ingest_knowledge
```

L’index SQLite fourni dans l’archive n’est pas pré-rempli avec les nouveaux chunks. Cette commande est nécessaire avant de tester les nouvelles connaissances. Le modèle d’embeddings configuré dans `.env` doit être disponible localement.
