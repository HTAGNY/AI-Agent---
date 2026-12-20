<<<<<<< HEAD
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
=======
# AI Agent — Building an Intelligent Assistant

## Project Overview

The goal of this project is to design and develop an intelligent assistant capable of handling tasks within a specific domain, such as technical support, insurance, legal documentation or academic advising.

Rather than relying on a simple prompt to guide an LLM, the idea is to build a reusable **agent harness** that controls how the model works, makes decisions and interacts with external tools.

The assistant should be able to understand a user's request, identify the task, select the appropriate skills, retrieve relevant information and use available tools to provide a reliable response.

An important part of the project is not just making the agent work, but also understanding and controlling what happens behind the scenes: which tools are called, why a particular skill is selected, how errors are handled and whether the final result can be trusted.

## Project Objectives

The assistant should be designed to:

- **Understand user requests:** identify the user's needs and determine which task needs to be performed.
- **Select the right skills:** choose from at least three reusable domain-specific skills depending on the request.
- **Retrieve information:** search relevant resources and use external tools when necessary.
- **Interact with tools:** communicate with tools through clearly defined and validated input/output schemas.
- **Manage task execution:** maintain the current state of a task and keep track of its progress.
- **Validate results:** check the outputs produced by the model and the tools before returning a final answer.
- **Handle uncertainty:** ask for clarification when information is missing or request human approval before performing sensitive actions.
- **Manage errors:** handle tool failures and missing information, with a limited number of retries.
- **Keep execution transparent:** record the agent's decisions and actions through trace logs.

## System Requirements

The project will be developed around several independent components to make the architecture easier to maintain, test and extend.

| Component | Description |
|---|---|
| Tool Registry | Centralizes the available tools and their input/output schemas. |
| Skill Registry | Stores and manages the different skills available to the agent. |
| Context Builder | Collects and organizes the information needed by the LLM. |
| Persistent State | Maintains task information and execution progress. |
| Guardrails | Defines execution rules, permissions and validation checks. |
| Trace Logs | Records the agent's decisions, tool calls, errors and results. |

## Reusable Skills

The assistant must include at least three reusable skills. Their exact implementation will depend on the domain selected for the project.

Potential examples include:

1. **Document Search:** retrieves relevant information from a collection of documents or knowledge sources.
2. **Diagnosis:** analyzes a problem using the available information and suggests possible solutions.
3. **Ticket Preparation:** prepares a structured report or support ticket based on the user's request and the results of previous steps.

Each skill should be modular and reusable, with clearly defined inputs, outputs and execution rules.

## Agent Workflow

The agent will follow an explicit workflow to ensure that each request is handled in a structured way.

1. **User Request:** the assistant receives a request.
2. **Task Identification:** the LLM analyzes the request and identifies the task.
3. **Skill Selection:** the appropriate skill is selected from the Skill Registry.
4. **Context Building:** relevant information and the current task state are collected.
5. **Tool Execution:** the selected skill uses the required tools.
6. **Validation:** tool outputs and intermediate results are checked.
7. **Error Handling:** missing information, invalid outputs or tool failures are handled within predefined execution limits.
8. **Human Approval:** the workflow pauses when an action requires human validation.
9. **Final Response:** the assistant provides its answer and keeps an execution trace.

## Evaluation

An important objective is to evaluate whether this architecture actually improves the way an AI assistant performs tasks.

To do so, the developed harness will be compared with two simpler approaches:

- A **prompt-based assistant**, relying mainly on a predefined prompt.
- A **fixed-pipeline assistant**, following a predefined sequence of operations.

The comparison will be based on annotated scenarios representing different situations within the selected domain.

The main evaluation criteria will include:

- **Task Success:** whether the assistant successfully completes the requested task.
- **Tool Errors:** the number of failed or invalid tool calls.
- **Unnecessary Actions:** whether the assistant performs operations that are not needed to complete the task.

This comparison should help determine whether using a structured harness makes the assistant more reliable, controllable and efficient.

## Technical Approach

The implementation will focus on modularity, reusability and transparency.

The main technical principles are:

- Separation of skills, tools and orchestration logic.
- Explicit schemas for tool communication.
- Persistent task state.
- Configurable execution limits and retry policies.
- Input and output validation.
- Human-in-the-loop mechanisms.
- Detailed execution traces.

## Expected Outcome

The final objective is to deliver a functional and reusable AI-agent architecture that goes beyond a basic chatbot.

The project should demonstrate how an LLM can be integrated into a controlled execution environment, where its decisions, interactions and outputs can be monitored and evaluated.

The emphasis will be on building an assistant that is not only capable of performing tasks, but also transparent, reliable and adaptable to different use cases.

---

*This project is developed as part of the LLM & Generative AI coursework.*
>>>>>>> af7ab0405c2a12304d6fb41127d61e5f22700b44
