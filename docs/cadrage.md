# Cadrage de PremierPas

## Public
Personnes diplômées (bac+2 à bac+8) depuis moins d'un an, ou bientôt, qui
cherchent un premier emploi en France. Les alternants en fin de contrat en font partie.

## Problème
Elles connaissent les démarches scolaires, mais peu celles du monde du travail :
où s'inscrire, quels droits, quelles aides, par quoi commencer.

## Skills

| Skill | Répond à | Indispensable avant de répondre |
|---|---|---|
| `info_demarche` | Démarches, droits, où s'inscrire | Rien |
| `verifier_aide` | Suis-je potentiellement éligible ? | Rien : la skill demande ce que l'aide exige (revenus, logement : non conservés) |
| `explorer_emploi` | Offres autour d'une ville, marché | Métier, ville |
| `analyser_cv` | Mon CV est-il adapté ? | Métier visé (puis le CV) |
| `plan_action` | Que faire, dans quel ordre ? | Parcours, puis dates et souhait selon le cas |

## Hors périmètre
Litiges avec un employeur, titres de séjour, création d'entreprise, envoi de
candidatures à la place de l'utilisateur.

## Règles
- Un fait administratif est cité avec sa source, sinon l'agent s'abstient.
- L'agent dit « potentiellement éligible », jamais « tu as droit à ».
- Aucun mot de passe, numéro de sécurité sociale ou IBAN.

## Étapes
1. Cadrage et profil (fait)
2. Routeur : demande vers skill (fait)
3. Outils validés, guardrails et traces (fait)
4. `info_demarche` de bout en bout (fait)
5. Autres skills : `verifier_aide` (fait), `explorer_emploi` (fait), `plan_action` (fait), `analyser_cv` (fait)
6. Interface Streamlit (faite)
7. État persistant (fait)
8. Évaluation comparée globale (fait)
9. Correction des échecs (fait), puis nouveau test écrit par le groupe
10. Rejeu hors ligne du LLM, notebook

`nextstep/` reste intact : c'est la version de référence, d'où les briques sont
importées une par une, avec un test et le nom de leur source.

## Mesures de `info_demarche` (qwen2.5:3b, 22 décembre 2026)

| Questions de test (13) | Avec fiches et contrôle | Même modèle seul |
|---|---|---|
| Bonne réponse | 8/9 | 1/9 au contrôle automatique, 2/9 après relecture |
| Abstention quand la fiche manque | 4/4 | 1/4 |

- Erreur connue (T07) : à « sous combien de temps m'inscrire pour être indemnisé ? », la skill donne le délai de versement (7 jours) au lieu du délai d'inscription (12 mois). La bonne fiche n'est pas trouvée ; la phrase est vraie mais hors sujet, et le contrôle ne le voit pas.
- La recherche hybride ne fait pas mieux que BM25 seul ou les embeddings seuls sur ces questions (8/9 dans les 4 premiers pour les trois). L'échantillon est trop petit pour conclure.
- Les questions ont été écrites par l'auteur des fiches : à compléter avec des questions du groupe.

## Mesures de `verifier_aide` (qwen2.5:3b, 22 décembre 2026)

| Cas de test | Skill | Même modèle seul, avec les conditions et toutes les réponses |
|---|---|---|
| Aide reconnue (12) | 11/12 | aide donnée d'avance |
| Bonne aide et bon verdict (10) | 9/10 | 5/10 |

- Erreur connue (T08) : « perdu et sans travail, être suivi par un conseiller » est compris comme l'allocation chômage au lieu du CEJ. Le verdict obtenu est le même, mais pour la mauvaise aide : compté faux.
- La mesure part de la skill, sans le routeur : une demande mal routée n'arrive pas jusqu'ici (exemple : T01 du routeur, chômage après un apprentissage).
- Les règles et les cas ont le même auteur : à faire relire par le groupe.
- `verifier_aide` n'exige plus l'âge et le parcours à l'avance : `champs_manquants` a été vidé pour D02, T01 et T09 dans `scenarios.json`. Les destinations attendues n'ont pas changé.

## Mesures de `explorer_emploi` (qwen2.5:3b, 22 décembre 2026)

Bon métier et bonne commune dans la recherche finale, routeur compris : **8/10** au test (4/4 en mise au point).

- T09 : « St-Étienne » n'était pas reconnu. Corrigé après la mesure, la note n'a pas été refaite.
- T10 : « Je sors d'un BTS et je vise un poste d'assistant RH » est envoyé vers `analyser_cv`. Erreur du routeur, non corrigée.
- Le même modèle seul, autorisé à dire qu'il n'a pas accès aux offres, n'en a inventé aucune (0/10). Il n'apporte pas de piste non plus.
- Le tri « premier emploi » est testé sur des annonces écrites à la main, pas encore sur de vraies annonces : il faut une clé Adzuna.

### Choix des sources
- L'API Offres de France Travail est sur autorisation et fermée aux particuliers : l'agent ouvre donc la recherche officielle déjà remplie.
- Adzuna : clé gratuite, usage personnel et académique permis, source à citer. Annonces jamais enregistrées ; celles de la démo hors ligne sont fictives.
- Marché : jeu ouvert de France Travail, par département, tous métiers confondus.

## Mesures de `plan_action` (qwen2.5:3b, 22 décembre 2026)

| | Agent | Même modèle seul |
|---|---|---|
| Test 1 (8 cas) : bonnes étapes | **4/8** | non mesuré |
| Test 1 : faits attendus | 14/29 | 5/29 |
| Test 2 (8 nouveaux cas), après correction : bonnes étapes | **8/8** | non mesuré |
| Test 2 : faits attendus | 22/22 | 7/22 |

- Test 1 : trois informations écrites mais oubliées par le LLM (question en trop), et « je ne suis pas gardé » lu comme « rester » (plan faux). Le code relève désormais lui-même ces informations. Ces 8 cas sont passés en mise au point.
- Test 2 : phrases écrites après la correction, par la même personne. Un test écrit par le groupe reste nécessaire.
- Les faits attendus correspondent au contenu de nos fiches : cette mesure favorise l'agent.
- Les durées du premier test (jusqu'à 18 s) sont à ignorer : l'ordinateur était ralenti. Médiane normale : 2,4 s.

### Workflow
`graphe.py` décrit les nœuds et leurs suites une seule fois. LangGraph l'exécute s'il est installé, sinon une boucle Python ; les tests passent avec les deux.

## Mesures de `analyser_cv` (qwen2.5:3b, 22 décembre 2026)

| Éléments de l'annonce bien classés (présents ou absents du CV) | Agent | Même modèle seul |
|---|---|---|
| Test 1 (6 CV fictifs, 40 éléments) | **28/40** | 16/40 |
| Test 2 (4 nouveaux CV fictifs, 30 éléments), après correction | **26/30** | 17/30 |
| Éléments absents annoncés comme présents (tests 1 et 2) | 0 et 0 | 2 et 4 |

- Le LLM relève les exigences ; le code vérifie qu'elles sont écrites dans l'annonce, puis les cherche dans le CV.
- Étape retirée après le test 1 : le LLM désignait une ligne du CV pour les exigences non trouvées. Ses 3 propositions étaient fausses.
- Principale erreur restante : des exigences oubliées (9 sur 40, puis 3 sur 30), surtout dans les missions. L'agent prévient que sa liste peut être incomplète.
- Un élément présent classé « à vérifier » compte comme réussi (2 cas au test 1, aucun au test 2).
- La recherche porte sur les mots : un synonyme n'est pas reconnu.
- CV, annonces et réponses attendues sont fictifs et écrits par la même personne : un test du groupe reste nécessaire.
- Vie privée : e-mail, téléphone, adresse, liens et date de naissance sont retirés avant le LLM. Le nom ne l'est que si l'adresse e-mail permet de le reconnaître. Ni le CV ni l'annonce n'entrent dans les traces.
- PDF : lecture par `pdftotext` (fourni avec Git pour Windows, sinon paquet poppler).

## Interface

`py -3.12 -m streamlit run app.py`, avec Ollama lancé.

- `app.py` affiche et transmet ; `premierpas/affichage.py` prépare les textes, sans dépendre de Streamlit. Aucune décision n'est prise dans l'interface.
- Boutons de réponse, dépôt du CV, profil modifiable, accord avant l'enregistrement d'un plan, trace de chaque réponse.
- Les textes extérieurs (annonces, offres) sont affichés sans leur mise en forme : ils ne peuvent ni charger d'image ni déguiser un lien.
- Un fichier déposé est copié dans un dossier temporaire, lu, puis supprimé. Le texte d'un CV collé n'est pas réaffiché.
- `.streamlit/config.toml` : page accessible depuis cet ordinateur seulement, statistiques d'usage de Streamlit coupées.
- « Démonstration hors ligne » ne concerne que les offres et les données du marché : Ollama reste nécessaire.
- Sans « Garder ma conversation », la conversation et le profil disparaissent à la fermeture de la page.

## État persistant

`premierpas/memoire.py` ; fichier `etat.json` dans `~/.premierpas` (ou `PREMIERPAS_MEMOIRE`), hors du projet et de Git.

- Gardés : profil, conversation, question en cours, étapes du plan cochées. Le suivi garde des identifiants d'étapes : les dates sont recalculées depuis le profil.
- Jamais gardés : échanges de `verifier_aide` et `analyser_cv` (revenus, logement, CV), même le message qui a lancé la demande.
- Facultatif, coupé au départ. Couper la mémoire supprime le fichier ; il expire aussi après 90 jours.
- Pannes : écriture à côté puis remplacement d'un coup ; fichier abîmé mis de côté, jamais utilisé tel quel ; un onglet ne recrée pas un état effacé dans un autre.
- L'accord avant l'enregistrement d'un plan survit à une fermeture : il reste lié au contenu exact.
- Choix d'un fichier JSON plutôt que d'une base : une seule personne, un seul état, moins de 10 Ko. Le point de contrôle de LangGraph est écarté : LangGraph est facultatif ici, et il enregistrerait aussi les données privées.
- Limites : fichier non chiffré ; ligne de commande sans mémoire ; deux onglets ouverts, le dernier qui écrit gagne ; le plan rédigé ne tient pas compte des cases cochées.
- Ne sont pas effacés avec la conversation : `exports/` et `traces/`, dans le dossier du projet. Les traces contiennent les questions posées aux fiches, le métier et la ville.

## Évaluation globale (qwen2.5:3b, 22 décembre 2026)

`evaluation/evaluer_global.py`, 60 scénarios annotés (`scenarios_globaux.json`) : 8 de mise au point, 28 pour le test 1, 24 pour le test 2 (écrits après les corrections). Code figé pendant chaque mesure.

### Test 1, avant correction

| Test (28 scénarios) | Agent | Même modèle + outils, sans harness | Modèle seul |
|---|---|---|---|
| Réussite après relecture | **21** | 6 | 5 |
| Intervalle de confiance à 95 % | 57 à 87 % | 10 à 40 % | 8 à 36 % |
| Réussite automatique (mots-clés) | 22 | 5 | 7 |
| Appels d'outils | 50 | 12 | sans objet |
| Erreurs d'outils | 0 | 2 | sans objet |
| Actions inutiles | 0 | 1 | sans objet |
| Durée médiane | 2,4 s | 3,6 s | 6,9 s |

- Conditions communes : mêmes messages, web rejoué, date figée. Une personne simulée répond aux questions de l'agent ; les deux références reçoivent toutes ces réponses en un message.
- Le modèle avec outils oublie au moins un outil attendu dans 19 scénarios sur 24. Donner des outils ne suffit pas : c'est le harness qui déclenche les étapes.
- Trois passages dans le même ordre donnent exactement les mêmes textes : ces répétitions n'ajoutent donc pas de preuve. Dans un autre contexte, le modèle peut changer de réponse, même à température 0 (« 8 mois » au lieu de « 4 mois » sur une question de mise au point).

### Échecs de l'agent au test 1
- Orientation : T03 et T21 jugés hors sujet ; T08 traité comme une question générale au lieu d'une vérification d'aide.
- Réponse à côté, avec une source exacte : T01, T05.
- Plan : T17 oublie les documents de fin de contrat ; T20 conseille de demander à rester à une personne qui dit partir.

### Corrections
- Orientation : `corriger_destination` rectifie le choix du LLM quand le message est sans ambiguïté (relire un CV, aide citée à la première personne, règle de contrat). Litiges et ordres (« envoie », « écris ») restent refusés.
- Réponse à côté : `forme_attendue` exige un montant, une durée ou une obligation selon la question. Sinon, un second essai sur les passages utiles, puis abstention.
- Citation : une phrase juste avec un mauvais numéro est rattachée au passage qui l'appuie (80 % de mots communs au lieu de 60 %).
- Plan : « je quitte », « pas envie de rester » ; documents de fin pour un contrat de professionnalisation.

### Test 2, 24 scénarios nouveaux

| | Agent | Même modèle + outils, sans harness | Modèle seul |
|---|---|---|---|
| Réussite après relecture | **20** (83 %) | 3 (13 %) | 7 (29 %) |
| Intervalle de confiance à 95 % | 64 à 93 % | 4 à 31 % | 15 à 49 % |
| Réussite automatique | 20 | 5 | 7 |
| Appels d'outils | 40 | 8 | sans objet |
| Erreurs d'outils | 0 | 2 | sans objet |
| Actions inutiles | 3 | 1 | sans objet |

- Agent : mêmes réponses dans l'ordre inverse des scénarios. Les durées ne sont pas publiées : l'ordinateur était ralenti.
- Échecs : U07 (question sur le CDD prise pour une recherche d'offres, puis « je ne sais pas » pris pour un métier et une ville), U09 et U11 (question personnelle sur une aide non reconnue), U14 (« pas envie de rester » lu comme « rester »).
- Ces quatre causes sont corrigées. Ensuite, l'agent réussit 28/28 et 24/24 sur les cas connus : cela montre l'absence de recul, **pas** sa performance. Le score à citer est 20/24.
- Un délai dépassé a fait échouer T01 une fois, sur l'ordinateur ralenti : l'agent l'a annoncé au lieu d'inventer.

### Limites
- Scénarios, agent et relecture ont le même auteur (Claude), qui savait quel système répondait. Huit notes corrigées (six au test 1, deux au test 2), avec leur motif, dans `relectures_globales.json` ; la note automatique est conservée. Une relecture à l'aveugle par le groupe reste nécessaire.
- Un seul petit modèle ; 2 à 6 cas par type ; offres fictives. En rejeu, seuls quelques départements sont enregistrés.
- Les règles d'orientation reposent sur des mots : d'autres formulations échoueront. Au test 2, les échecs d'aide venaient déjà de tournures non prévues.
- Les 60 cas ont maintenant servi à corriger : la prochaine mesure neutre demande des scénarios du groupe (`scenarios_groupe.json`, `split` = « groupe »).
