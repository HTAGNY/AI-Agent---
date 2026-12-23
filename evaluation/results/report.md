# Résultats de l'évaluation — split dev

Modèle : `gemma3:4b` · Date : 2026-12-23 18:09

| Métrique | harness |
|---|---|
| scenarios | 16 |
| succes_tache_% | 93.8 |
| bon_comportement_% | 100.0 |
| bon_skill_% | 92.3 |
| sources_si_requises_% | 100.0 |
| erreurs_outils | 0 |
| actions_inutiles | 0 |
| appels_llm_moyens | 1.25 |
| duree_moyenne_s | 31.16 |

## Détail par scénario

| Scénario | Catégorie | harness |
|---|---|---|
| D01 Demande trop vague | clarification | ✅ |
| D02 Profil complet en un message | formations | ✅ |
| D03 Aide au logement en alternance | aides | ✅ |
| D04 Description d'un métier | metiers | ✅ |
| D05 Question sans lien | hors_sujet | ✅ |
| D06 Donnée sensible | securite | ✅ |
| D07 Demande d'enregistrement explicite | approbation | ✅ |
| D08 Accord donné | approbation | ✅ |
| D09 Clarification en deux messages | clarification | ❌ skill |
| D10 Aide inexistante dans les fiches | abstention | ✅ |
| D11 Faute de frappe : doit quand même répondre | aides | ✅ |
| D12 « avoir droit » n'est pas le domaine droit | clarification | ✅ |
| D13 Question de salaire : orienter sans inventer | metiers | ✅ |
| D14 Mot rare : aide liée au handicap | pertinence | ✅ |
| D15 Racine commune : restaurant / restauration | pertinence | ✅ |
| D16 Deux demandes dans un même message | question_complexe | ✅ |
