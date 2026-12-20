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
