# Changelog

## 0.18.0 — Fiabilité des réponses, vie privée et reproductibilité
- Contrôle d'ancrage des réponses RAG (`filtrer_phrases_non_ancrees`) : toute phrase contenant un nombre
  (montant, délai, date, pourcentage) absent des extraits et de la question est retirée ; aides, formations
  et métiers l'appliquent. Si rien de vérifiable ne reste, le skill s'abstient ou utilise son repli.
- Skill aides : les extraits faibles (score < 0,3 ou < 80 % du meilleur) ne sont plus transmis au LLM.
- Garde-fous d'entrée élargis : n° de sécurité sociale écrit avec espaces, carte bancaire en 4 groupes, IBAN.
- Traces : un message refusé par les garde-fous n'est plus écrit dans `traces/*.jsonl`.
- Registre d'outils : validation des sorties (`Tool.sortie`), nouvelle tentative réservée aux pannes
  passagères, appels refusés comptés dans le budget.
- Analyse : consigne recentrée sur la classification, 6 derniers échanges au lieu de 24, profil non dupliqué,
  pas de nouvel essai après un délai dépassé.
- Conversation : une nouvelle demande explicite après une question (« et pour les bourses ? ») n'est plus
  renvoyée vers le skill en attente ; « quitter Paris » n'enregistre plus l'Île-de-France comme préférence.
- Reproductibilité : versions des dépendances, `.env.example` restauré, commandes d'évaluation dans le README.
- Tests : `tests/test_corrections_v018.py`.

## 0.14.1 — Compréhension des demandes naturelles
- Ajout d'une extraction déterministe des informations explicitement communiquées : diplôme actuel, niveau et spécialité.
- Ajout d'un routage de secours lorsque Qwen ne renvoie pas une analyse JSON exploitable.
- Une intention clairement formulée dans le message prime sur une classification hésitante du modèle.
- Le prompt d'analyse précise qu'une demande de formation après un BUT est une intention de poursuite d'études, et interdit les clarifications redondantes.
- Ajout de tests de régression sur les formulations naturelles, notamment « après un BUT en sciences des données ».
- Architecture et ordre des nœuds LangGraph inchangés.

## 0.10.2 — Cohérence des consignes de réponse
- Correction d'une contradiction entre le prompt système (qui demandait de citer les sources dans le texte) et le prompt RAG (qui demandait de ne pas les citer).
- Renforcement du nettoyage des introductions attribuant la réponse aux documents et des recommandations génériques de consultation de sources.
- Nettoyage défensif des fragments de liens mal formés.
- Validation locale : 46 tests réussis, 0 échec.
- Limite : la qualité factuelle de la génération Qwen doit toujours être vérifiée sur l'installation locale.

## 0.10.1 — Sources uniquement en fin de réponse
- Renforcement du nettoyage post-génération : retrait des formulations d'attribution (« selon… », « recommande… ») et des invitations génériques à consulter une source dans le corps du texte.
- Suppression des URL éventuellement réintroduites par le modèle dans le corps de la réponse.
- Conservation des organismes lorsqu'ils représentent une démarche concrète (ex. CAF, impôts).
- Ajout de tests de non-régression sur ces règles.

## 0.10.0 — Pertinence documentaire et abstention renforcées
- Ajout d'un filtre lexical minimal après la recherche vectorielle : une similarité sémantique élevée ne suffit plus à faire passer un document sans terme thématique partagé.
- Pondération renforcée du recouvrement lexical dans le classement des passages.
- Retrait des libellés `[Source n]` et des URL du contexte présenté au modèle ; les références canoniques restent gérées par l'application.
- Consigne renforcée pour interdire les références et rubriques de sources dans le texte généré.
- Ajout de tests de non-réponse sur une question de bourse sans document pertinent et de conservation d'un passage pertinent sur le déménagement.

## Validation 0.10.0
- Tests automatisés : 44 réussis, 0 échec dans l'environnement de développement.
- Tests ciblés : rejet d'un passage sémantiquement proche mais lexicalement hors sujet ; conservation d'un passage pertinent sur le déménagement.
- La génération réelle avec Qwen doit être revérifiée localement après ré-ingestion.
- Décision : conditionnelle, en attente de tests fonctionnels avec Ollama et vérification humaine des réponses.

# Changelog

## 0.8.0 — Correction du routage RAG et couverture déménagement
- Détection automatique du domaine pour les appels directs au RAG/CLI lorsque le domaine n'est pas fourni.
- Le CLI transmet désormais explicitement le domaine détecté, évitant de mélanger les corpus emploi et administratif.
- Ajout d'une fiche documentaire dédiée au déménagement, basée sur Service-Public.fr et son téléservice de changement d'adresse.
- Renforcement du prompt pour interdire la transformation d'une possibilité en obligation et l'ajout de procédures absentes des extraits.
- Ajout de tests de détection de domaine, de liste blanche et de filtrage effectif.
- Re-ingestion requise pour indexer le nouveau document.

## 0.7.0 — Amélioration du RAG et des citations
- Filtrage des documents récupérés selon le domaine de la demande.
- Classement des passages combinant similarité vectorielle et recouvrement lexical.
- Le profil utilisateur ne modifie plus la requête de recherche documentaire.
- Citations demandées dans le corps de la réponse et suppression des bibliographies générées en doublon.
- Sources affichées séparément comme documents consultés.
- Tests dédiés au filtrage par domaine et au format des citations.

## 0.6.0 — Phase 5
- Ajout d'un suivi d'actions persistant localement dans SQLite.
- Enregistrement explicite des étapes proposées depuis l'interface.
- Affichage des actions par session et cases à cocher pour suivre leur réalisation.
- Isolation des opérations par session, déduplication et tests dédiés.

## 0.5.0 — Phase 4
- Intégration d'un adaptateur RAG contextualisé dans les quatre skills, avec récupération enrichie par domaine et profil.
- Repli déterministe et catalogue de sources si Ollama ou l'index local est indisponible.
- Parcours administratif spécifique au déménagement et au changement d'adresse.
- Routage amélioré pour les formulations liées au déménagement.
- Ajout de tests de routage, de pertinence métier et de construction du contexte non sensible.

## 0.4.0 — Phase 3
- Ajout d'un profil jeune enrichi et facultatif.
- Ajout de la fusion non destructive des profils et de la persistance SQLite avec migration du schéma.
- Ajout de questions de clarification par domaine.
- Refonte de l'interface Streamlit pour collecter les informations utiles et isoler les sessions.
- Augmentation du timeout Ollama par défaut à 180 secondes pour les générations sur CPU.
- Ajout de tests de fusion et de persistance du profil.

## 0.3.0 — Phase 2
- Ajout d'une identité centralisée, d'un pipeline d'ingestion documentaire et du RAG local avec Ollama.

## 0.2.0 — Phase 1
- Première orchestration Agent Harness, registre de skills, configuration Ollama et tests du workflow.

## Validation 0.7.0
- Tests automatisés : 36 réussis, 0 échec.
- Évaluation synthétique du routage : intention 100 %, skill 100 % sur 12 scénarios de test.
- Qualité des réponses avec Qwen en direct : à valider sur l'environnement local.
- Décision : conditionnelle, en attente d'une validation humaine des réponses et des sources.

## Validation 0.8.0
- Tests automatisés : 41 réussis, 0 échec.
- Détection de domaine et filtrage automatique testés avec doubles déterministes.
- La génération réelle avec Qwen et la qualité factuelle en environnement local restent à revalider après ré-ingestion.
- Décision : conditionnelle.

## 0.9.0 — Sources regroupées en fin de réponse
- Le prompt RAG demande désormais une réponse sans marqueurs de citation, numéros de sources ni URL dans le corps du texte.
- Les sources sont présentées séparément à la fin par le CLI et l'interface Streamlit.
- Nettoyage défensif des marqueurs `[Source n]` et des bibliographies que le modèle pourrait malgré tout générer.
- Ajout de tests couvrant les citations en ligne, les bibliographies et les différentes variantes de titres de sources.

## Validation 0.9.0
- Tests automatisés : 42 réussis, 0 échec.
- Les tests vérifient le prompt, le retrait des citations en ligne et la suppression des bibliographies générées.
- La génération réelle avec Qwen doit être vérifiée sur l'environnement local.
- Décision : conditionnelle, en attente de vérification CLI/Streamlit avec Ollama.

## v0.15.0 — harmonisation des réponses et fiabilisation des catalogues

- Les Skills Formations et Métiers utilisent désormais le même service de rédaction Qwen fondé sur les données effectivement retrouvées, comme le Skill Aides.
- Le prompt de synthèse demande de répondre à la question, de comparer les pistes disponibles et de signaler explicitement les informations absentes plutôt que de les inventer.
- Un repli déterministe conserve les résultats documentés si Ollama est indisponible.
- Le contexte Ollama est fixé à 8 192 tokens et la génération dispose d'une limite explicite pour éviter les réponses tronquées.
- Correction du filtre `alternance=False` dans la recherche de formations.
- Déduplication des identifiants dans les catalogues et suppression des doublons présents dans les fichiers livrés.
- Correction du répertoire racine de `scripts/import_national_referentials.py` : les imports sont maintenant écrits dans le dossier `data/` du projet, et non dans son dossier parent.
- Ajout de tests de non-régression pour les doublons et le filtre d'alternance.

Limite : les imports nationaux restent des documents RAG génériques. Ils ne constituent pas encore des catalogues structurés et filtrables de bout en bout. L'évaluation enregistrée dans `evaluation/results/` a été réalisée avec `gemma3:4b` ; elle ne valide donc pas les performances de cette version avec `qwen2.5:3b`.

## v0.16.0 — compréhension, contraintes strictes et traçabilité discrète
- Les contraintes de région et de niveau sont désormais des filtres stricts pour les formations : une formation hors région ne peut plus être classée comme recommandation.
- Ajout de la persistance des préférences négatives explicites (ex. refus de la cybersécurité) et exclusion des intitulés correspondants.
- Renforcement du traitement des demandes orientées données : elles ne sont plus assimilées automatiquement à toute formation informatique ; en l'absence de formation Data suffisamment documentée, l'agent s'abstient plutôt que de proposer une piste hors sujet.
- Le registre documentaire est enrichi avec des références complémentaires sur les aides étudiantes, les catalogues de formation et les métiers. Les nouvelles entrées sont marquées `reference_a_importer` : elles ne sont pas présentées comme des données déjà ingérées.
- Les traces détaillées restent écrites dans `traces/<session>.jsonl`, mais ne sont plus affichées sous chaque réponse dans Streamlit.
- Remplacement du workflow LangGraph linéaire par un exécuteur local déterministe ; suppression de la dépendance LangGraph.
- Chargement paresseux du client Ollama pour permettre les tests unitaires sans serveur Ollama installé ou démarré.
- Ajout d'un audit reproductible `python scripts/validate_project.py`.
