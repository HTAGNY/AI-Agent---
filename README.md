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

## Documentation
- `docs/01_besoin.md` : besoin, MVP et limites.
- `docs/02_architecture.md` : choix d'architecture et ordonnancement.
- `docs/sources_donnees_et_recette.md` : sources, statut réel d'intégration et protocole de recette.


## Données documentaires v0.14.0

Les fiches des dossiers `data/processed/aides`, `formations` et `metiers` sont toutes indexées par le moteur de recherche documentaire. Le registre `data/sources/sources_officielles.json` documente les référentiels à importer et leur statut. Voir `docs/enrichissement_donnees_v0.14.0.md` pour les limites, la politique de salaire et le protocole de recette. Les catalogues complets ONISEP/ROME/Parcoursup/RNCP et les séries salariales géographiques restent à importer : les URLs seules ne signifient pas que ces données sont présentes localement.


## Amélioration 0.14.1 — compréhension conversationnelle
Le routeur combine désormais l'analyse Qwen avec des règles déterministes de secours pour les intentions explicites. Les informations directement mentionnées (par exemple « après un BUT en sciences des données ») alimentent le profil avant la vérification des préconditions du Skill. Le modèle reste `qwen2.5:3b` par défaut. Les règles ne déduisent pas les informations absentes et ne remplacent pas la vérification des conditions d'admission auprès des établissements.


## Version 0.16.0 — compréhension et contraintes renforcées

Les régions et niveaux sont filtrés strictement pour les formations. Les refus explicites de domaines sont mémorisés comme préférences négatives et exclus des résultats. Les recherches orientées données ne sont pas assimilées à n’importe quelle formation informatique : en l’absence de correspondance documentée, NEXT STEP s’abstient. Les traces détaillées sont conservées dans `traces/<session>.jsonl` sans être affichées sous chaque réponse. Le registre de sources a été enrichi ; les entrées `reference_a_importer` sont des références à intégrer, pas des données déjà ingérées.

## Version 0.15.0 — réponses harmonisées

Les Skills Formations, Métiers et Aides utilisent désormais une rédaction Qwen fondée sur les données locales récupérées. Les catalogues structurés restent indicatifs et doivent être enrichis avec les exports nationaux mappés dans les schémas de l'application.

Le script `scripts/import_national_referentials.py` télécharge des ressources ouvertes et les transforme en fiches documentaires RAG. Il ne suffit pas à lui seul à alimenter les catalogues structurés filtrables. Les sources listées dans la documentation ne sont pas toutes des bases importées ni des API interrogées en direct.

Modèle par défaut : `qwen2.5:3b` (surcharge possible avec la variable d'environnement `OLLAMA_MODEL`).


## Évolution v0.17.0 — couverture nationale des parcours

- Extension du catalogue d'orientation à 49 entrées (8 entrées initiales et 41 parcours génériques complémentaires).
- Couverture élargie : droit, santé et paramédical, ingénierie, informatique, sciences, psychologie, social, commerce, gestion, finance, RH, communication, arts, architecture, sport, éducation, agriculture, environnement, tourisme et langues.
- Les parcours génériques sont explicitement marqués `parcours_orientation_generique` et `verification_requise: true`. Ils ne constituent pas des offres locales vérifiées et ne doivent pas être présentés comme des places ouvertes.
- Extension de l'extraction déterministe des domaines cités par l'étudiant.

Limite connue : le catalogue enrichi décrit des voies et diplômes à explorer. Il ne remplace pas l'import des offres établissement par établissement depuis les catalogues officiels. Les filtres de région ne doivent donc pas transformer une entrée nationale en offre locale.

## Révision v0.17.1 — préparation de l'évaluation finale
- Le jeu de scénarios est normalisé et contient désormais **37 cas annotés** : 17 développement et 20 test.
- Trois scénarios de test supplémentaires couvrent les aides des étudiants internationaux, les parcours de santé réglementés et les salaires régionaux sans chiffres inventés.
- Le test `tests/test_evaluation_dataset.py` vérifie automatiquement le format et la séparation dev/test.
- Le diagramme `docs/architecture.mmd` correspond au workflow réellement livré.
- Voir `docs/validation_v0.17.1.md` pour les contrôles et les commandes d'évaluation avec Qwen 2.5:3b.

**Important :** les résultats présents dans `evaluation/results/` sont historiques (Gemma 3:4b, 17 cas test). Ils ne doivent pas être présentés comme les résultats de Qwen 2.5:3b. Relancer `python evaluation/run_evaluation.py --split test` avec Ollama et le modèle cible avant de finaliser le rapport.
