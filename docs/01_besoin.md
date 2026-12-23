# NEXT STEP — Besoin, cible et périmètre MVP

## Projet académique retenu
**Project 1 — Domain Specific Agent Harness**, domaine choisi : accompagnement à l'orientation scolaire et académique.

## Objectif
Aider les lycéens et étudiants, de la Terminale au Bac+5, à explorer des formations, comprendre les métiers et débouchés, et identifier les aides financières étudiantes pertinentes. L'agent conseille et explique; il ne décide jamais à la place de l'étudiant.

## Public cible
Lycéens et étudiants en formation initiale. Les cas de reprise d'études après expérience professionnelle peuvent être traités uniquement lorsqu'ils restent proches d'un parcours étudiant; la reconversion professionnelle complète et la formation continue ne sont pas couvertes par le MVP.

## Trois fonctions principales (Skills obligatoires)
1. **Formations** : rechercher et comparer selon niveau, domaine, localisation et préférences; expliquer les voies d'accès et les prérequis à partir de sources.
2. **Métiers** : décrire missions, compétences, secteurs et débouchés; relier les métiers aux parcours de formation.
3. **Aides** : identifier des aides étudiantes potentielles, leurs conditions et démarches à partir de fiches sourcées; s'abstenir si les éléments sont insuffisants.

Skills de support : `parcours` (clarification et réflexion sur l'orientation), `discussion` (questions de suivi liées au domaine), `suivi` (favoris avec consentement).

## Inclus
- Personnalisation par profil académique, centres d'intérêt, région et préférences.
- Conversation contextuelle, questions de clarification non répétitives et changements de sujet liés au périmètre.
- Réponses sourcées et abstention lorsque les données locales ne suffisent pas.
- Profil et préférences locaux, historique conversationnel local et mini-suivi de formations favorites avec accord explicite.
- Explication des démarches directement nécessaires à une aide étudiante (DSE, aide au logement, etc.).

## Hors périmètre MVP
- Recherche d'offres de stage, d'alternance ou d'emploi en temps réel.
- Accompagnement autonome à la recherche d'emploi/alternance, CV, lettres de motivation, candidatures et préparation aux entretiens.
- Gestion avancée des candidatures, relances et objectifs.
- Démarches administratives générales sans lien direct avec une aide ou un parcours étudiant.
- Formation continue, CPF et reconversion professionnelle.
- Agent social généraliste ou assistant administratif universel.

Pour ces demandes, NEXT STEP doit annoncer clairement la limite et orienter vers un service officiel adapté. Les métiers et débouchés restent dans le périmètre à titre d'information d'orientation.

## Cas d'usage MVP
- Une lycéenne compare BUT, CPGE et école d'ingénieurs en robotique dans sa région.
- Un étudiant compare plusieurs masters après un BUT.
- Une étudiante envisage une réorientation après une première année de licence.
- Un étudiant explore les métiers accessibles après son diplôme.
- Un étudiant demande les conditions d'une bourse ou d'une aide au logement liée à ses études.
- Un étudiant demande une explication complémentaire ou change de sujet entre formation, métier et aide.
- Un étudiant demande l'enregistrement de formations favorites; l'agent sollicite son accord avant toute sauvegarde.

## Règles de comportement
- Ne jamais inventer une formation, une offre, un montant, une date, un prérequis ou une condition d'éligibilité.
- Ne jamais garantir une admission, une embauche ou l'obtention d'une aide.
- Ne pas enfermer l'étudiant dans son profil; ses préférences sont des indications modifiables.
- Ne pas présenter une source référencée comme si elle était interrogée en direct.
- Ne pas enregistrer un favori ou effectuer une action de suivi sans accord explicite.
- Limiter la collecte aux informations utiles; proposer un effacement de la mémoire locale.
