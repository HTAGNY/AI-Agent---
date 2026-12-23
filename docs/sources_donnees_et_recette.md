# NEXT STEP — Sources de données et recette MVP

## Règle de transparence
Les liens listés ci-dessous sont des sources de référence. Ils ne signifient pas que NEXT STEP les interroge en direct. Les catalogues JSON livrés sont des échantillons locaux. Avant toute réponse à caractère réglementaire, les informations doivent être vérifiées sur le portail officiel.

## Sources par fonction

| Fonction MVP | Source | Utilisation | Statut réel |
|---|---|---|---|
| Formations initiales | ONISEP Idéo | Référentiel de formations, établissements et liens métiers | Source à importer; catalogue local échantillon |
| Formations post-bac | Parcoursup / données ESR | Offre, localisation, caractéristiques de formations | Source à importer; pas de requête live |
| Masters | Mon Master | Vérifier les masters et les modalités de candidature | Lien de vérification; pas d'import complet |
| Certifications | France compétences / RNCP | Vérifier le niveau et l'enregistrement des certifications | Source de référence; pas d'import complet |
| Métiers | France Travail / ROME 4.0 | Appellations, activités et compétences | Source à importer; catalogue local échantillon |
| Métiers | ONISEP | Fiches métiers, parcours et formations associées | Source de vérification; pas d'interrogation live |
| Métiers cadres | APEC | Repères sur métiers cadres et compétences | Source de vérification; non intégrée au corpus |
| Bourses et DSE | Service-Public.fr, Étudiant.gouv.fr, Crous | Conditions, calendrier et démarches | Fiches locales partielles; vérifier l'année de mise à jour |
| Logement étudiant | CAF, Action Logement | Aides au logement et démarches liées aux études/alternance | Fiches locales partielles |
| Aides jeunes | 1 jeune 1 solution, France Travail | Dispositifs d'accompagnement pertinents pour les jeunes étudiants | Fiches locales partielles; rester dans le cadre du MVP |

## Sources explicitement hors MVP
France Travail offres d'emploi, plateformes de stage, outils de CV/candidature, services de reconversion et démarches administratives générales ne sont pas des sources de recherche fonctionnelle de ce MVP. Elles peuvent apparaître comme orientation externe dans une réponse de limite, sans prétendre fournir une recherche ou un accompagnement intégré.

## Références officielles
- ONISEP Idéo : https://www.data.gouv.fr/datasets/ideo-formations-initiales-en-france
- ONISEP métiers : https://www.onisep.fr/decouvrir-les-metiers
- Parcoursup : https://www.parcoursup.gouv.fr/
- Mon Master : https://www.monmaster.gouv.fr/
- France compétences / RNCP : https://www.francecompetences.fr/
- ROME 4.0 : https://www.data.gouv.fr/datasets/repertoire-operationnel-des-metiers-et-des-emplois-rome
- Service-Public : https://www.service-public.gouv.fr/
- Étudiant.gouv : https://www.etudiant.gouv.fr/
- Crous : https://www.etudiant.gouv.fr/fr/les-crous-qui-sommes-nous
- CAF : https://www.caf.fr/
- Action Logement : https://www.actionlogement.fr/
- 1 jeune 1 solution : https://www.1jeune1solution.gouv.fr/

## Fonctionnement réel de la recherche
- Formations : filtre exact sur le catalogue local (domaine, niveau d'entrée, région et préférences).
- Métiers : score lexical sur les fiches locales.
- Aides : recherche lexicale pondérée sur les fiches documentaires locales; Qwen reformule uniquement à partir des passages fournis.
- Conversation : Qwen reçoit le profil, les préférences et l'historique récent. Il ne doit pas inventer de données d'admission ou d'éligibilité.
- Pas d'embeddings/vector store, pas d'offres de stage/emploi en temps réel et pas d'API officielle connectée dans cette version.

## Recette fonctionnelle (au moins 20 scénarios pour le Project 1)
Créer un jeu annoté séparé en développement et test. Chaque cas doit préciser : message, profil initial, contexte, Skill attendu, outils attendus, réponse attendue, sources requises, critères de réussite et comportement d'abstention.

1. Recherche de formations par domaine/niveau/région.
2. Comparaison de deux types de formations (BTS/BUT, licence/Bachelor).
3. Formation après bac+2.
4. Formation après bac+3.
5. Formation sans résultat local : abstention et orientation vers les portails.
6. Domaine déjà renseigné dans le profil : ne pas le redemander.
7. Changement de région dans la conversation.
8. Question de suivi sur les prérequis d'une formation.
9. Découverte d'un métier à partir d'un intérêt.
10. Missions et compétences d'un métier.
11. Comparaison de deux métiers.
12. Métier absent du catalogue : abstention.
13. Aide au DSE/bourse.
14. Aide au logement étudiant.
15. Aide Mobili-Jeune si directement liée à une formation en alternance.
16. Question d'éligibilité sans données suffisantes : demander les informations minimales ou s'abstenir, jamais garantir.
17. Démarche administrative générale : expliquer la limite MVP et orienter.
18. Recherche d'emploi ou de stage : expliquer la limite MVP et orienter.
19. Question hors sujet : refus poli et redirection.
20. Favoris : demander confirmation avant enregistrement.
21. Mémoire : reprendre une préférence communiquée au début.
22. Correction explicite d'une préférence : la nouvelle valeur remplace l'ancienne.
23. Effacement mémoire : vérifier que transcript, profil et préférences sont effacés.
24. Panne Ollama ou sortie invalide : message contrôlé, pas d'invention.

## Critères d'acceptation
- Les 3 Skills principaux (formations, métiers, aides) sont sélectionnables.
- Au moins 20 scénarios annotés, séparés entre développement et test.
- Les sources citées correspondent à des documents réellement récupérés.
- Aucune condition, date, place, montant ou admission n'est inventé.
- Profil et mémoire conversationnelle influencent les réponses sans enfermer l'étudiant dans son profil.
- Les favoris nécessitent un consentement explicite.
- Les erreurs, abstentions, appels d'outils et transitions sont inspectables dans les traces.
