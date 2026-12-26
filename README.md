# NEXT STEP 🧭 — Domain Specific Agent Harness

Assistant conversationnel d'orientation scolaire et professionnelle pour lycéens et étudiants (Terminale à Bac+5). Le projet correspond au **Project 1 — Domain Specific Agent Harness**, avec l'academic advising comme domaine.

## Périmètre MVP
- Recherche et comparaison indicative de formations.
- Exploration des métiers, compétences et débouchés.
- Recherche d'aides financières étudiantes et explication des démarches directement liées.
- Clarification du besoin, orientation/réorientation dans le parcours scolaire et conversation contextuelle.
- Profil, préférences et favoris; l'enregistrement de favoris nécessite un accord explicite.

Hors MVP : recherche d'offres de stage/emploi en direct, accompagnement autonome à l'alternance, CV/candidatures/entretiens, suivi avancé, démarches administratives générales, formation continue et reconversion professionnelle. Pour ces demandes, NEXT STEP indique sa limite et oriente vers un service pertinent. Les débouchés métiers restent couverts comme information d'orientation.

## Harness et architecture
Workflow local déterministe (sans dépendance LangGraph), avec l'ordonnancement :
`garde_fous → approbation → analyser → verifier → executer → repondre`.
Le code contrôle les transitions, le registre d'outils, le registre de Skills, les schémas Pydantic, les budgets d'appels, les erreurs, les demandes de clarification et les traces. Skills MVP : `formations`, `metiers`, `aides`, `parcours`, `discussion`, `suivi` (6 Skills réutilisables, dont les 3 fonctions centrales exigées).

## Mémoire et confidentialité
- Profil et préférences conservés localement pour la session.
- Transcript local conservé pour les questions de suivi; une fenêtre récente est transmise au modèle.
- Les messages ne sont plus dupliqués automatiquement dans une mémoire de faits durable.
- Les favoris ne sont enregistrés qu'après accord explicite.
- Bouton d'effacement disponible dans l'interface.
- Ne pas saisir de données sensibles (identifiants, coordonnées bancaires, numéro de sécurité sociale, etc.).

## Données et recherche
- Formations : filtrage déterministe d'un catalogue JSON local par domaine, niveau, région et préférences.
- Métiers : classement lexical déterministe du catalogue JSON local.
- Aides : recherche lexicale pondérée dans les fiches documentaires locales, génération contrainte par les extraits et abstention si la preuve est insuffisante.
- Les catalogues livrés sont des échantillons, pas des référentiels nationaux exhaustifs. Une source référencée n'est pas nécessairement téléchargée ni interrogée en direct.
- Pas d'embeddings, de base vectorielle, ni d'offres temps réel dans cette version.

## Installation (PowerShell)
```powershell
py -3.12 -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python scripts/import_national_referentials.py
ollama pull qwen2.5:3b
python -m streamlit run app/streamlit_app.py
```

## Tests
```powershell
python -m pytest -q
python scripts/validate_project.py
```

## Évaluation comparée (Ollama requis)
```powershell
ollama pull qwen2.5:3b
python evaluation/run_evaluation.py --split test      # harness vs prompt seul vs pipeline figé
python evaluation/run_evaluation.py --split dev
```
Les résultats sont écrits dans `evaluation/results/` (`metrics.json`, `report.md`, sorties brutes).
L'option `--simule` sert uniquement à vérifier le script : ses chiffres n'ont aucune valeur expérimentale.

## Configuration
Les paramètres du modèle se règlent par variables d'environnement, décrites dans `.env.example`.

## Documentation
- `docs/01_besoin.md` : besoin, MVP et limites.
- `docs/02_architecture.md` : choix d'architecture et ordonnancement.
- `docs/sources_donnees_et_recette.md` : sources, statut réel d'intégration et protocole de recette.

- Voir `docs/validation_v0.17.1.md` pour les contrôles et les commandes d'évaluation avec Qwen 2.5:3b.

**Important :** les résultats présents dans `evaluation/results/` sont historiques (Gemma 3:4b, 17 cas test). Ils ne doivent pas être présentés comme les résultats de Qwen 2.5:3b. Relancer `python evaluation/run_evaluation.py --split test` avec Ollama et le modèle cible avant de finaliser le rapport.
