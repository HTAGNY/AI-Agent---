# Résultats de l'évaluation — split dev

Modèle : `gemma3:4b` · Date : 2026-12-23 17:07

| Métrique | harness |
|---|---|
| scenarios | 12 |
| succes_tache_% | 91.7 |
| bon_comportement_% | 100.0 |
| bon_skill_% | 88.9 |
| sources_si_requises_% | 100.0 |
| erreurs_outils | 0 |
| actions_inutiles | 0 |
| appels_llm_moyens | 1.08 |
| duree_moyenne_s | 29.55 |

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
