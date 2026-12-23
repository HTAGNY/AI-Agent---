# Enrichissement des connaissances – v0.14.0

Date de vérification des fiches de démarrage : 23/12/2026.

## Contenu local ajouté
- Aides : 14 fiches préexistantes + 13 fiches thématiques ajoutées (mobilité internationale, Erasmus études/stages, étudiants internationaux, Campus Bourses, Études en France, aides régionales sanitaires/paramédicales, Outre-mer/LADOM, logement, restauration, handicap, urgence Crous, jobs étudiants campus).
- Formations : 10 fiches repères ajoutées (BTS, BUT, licence, master, ingénieur CTI, paramédical, infirmier, voies santé, CPGE, apprentissage, reconnaissance des diplômes).
- Métiers : 18 fiches missions et cadre étudiant ajoutées aux fiches catalogue, plus 3 fiches de méthodologie salariale (Data Emploi, Apec, Michael Page) et une fiche missions étudiantes.
- Registre de sources : `data/sources/sources_officielles.json` classe 8 sources métiers, 8 sources formations et 15 sources aides/mobilité avec statut d'intégration.

## Limites explicites
Les exports complets ONISEP Idéo, ROME 4.0, Parcoursup, RNCP, données salariales Data Emploi/Insee et tableaux Apec/Michael Page ne sont PAS intégrés comme bases exhaustives dans cette archive. Les fiches ajoutées sont des repères documentaires avec liens sources. Les salaires chiffrés par métier et département nécessitent l'import des jeux statistiques sous-jacents ou un connecteur Data Emploi. Les données de Michael Page sont protégées par leurs conditions de réutilisation : ne pas aspirer massivement leur site.

## Recherche RAG
Le chargeur documentaire lit maintenant les dossiers `aides`, `formations` et `metiers`. Les Skills formation et métier interrogent leur corpus documentaire dédié en complément des catalogues structurés. Les sources sont conservées dans les résultats. Les fiches repères de diplômes ne doivent pas être confondues avec une offre locale ouverte à candidature.

## Recette à effectuer
1. « Quel salaire pour un data analyst en Bretagne ? » : vérifier que l'agent distingue salaire observé / proposé et demande l'année ou le département si nécessaire.
2. « Quelles missions un étudiant en BUT informatique peut-il faire dans une équipe data ? » : distinguer projet tutoré, stage et emploi étudiant.
3. « Je suis étudiant ingénieur, comment partir un semestre à l'étranger et financer mon séjour ? » : AMI, Erasmus+, bureau international, calendrier et conditions.
4. « Je suis étudiant étranger et je viens en France en école d'ingénieurs, quelles aides ? » : Campus France, Études en France, bourses selon nationalité/statut, logement et Crous.
5. « Je veux devenir kinésithérapeute, quelles études ? » : voie d'accès réglementée, diplôme, établissements et bourses régionales; pas de généralisation.

## Imports massifs à réaliser ensuite
- ONISEP Idéo formations et métiers (API ou export officiel).
- ROME 4.0 France Travail (activités, compétences, appellations, contextes).
- Parcoursup campagne courante + Mon Master campagne courante.
- RNCP / Répertoire spécifique avec dates de validité.
- Data Emploi (salaires proposés et observés séparés) + Insee Base Tous salariés.
- Apec 111 familles cadres et baromètre régional; Michael Page uniquement via accès et réutilisation autorisés.
