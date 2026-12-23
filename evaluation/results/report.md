# Résultats de l'évaluation — split test

Modèle : `gemma3:4b` · Date : 2026-12-23 18:57

| Métrique | harness | prompt_seul | pipeline_fige |
|---|---|---|---|
| scenarios | 17 | 17 | 17 |
| succes_tache_% | 76.5 | 35.3 | 35.3 |
| bon_comportement_% | 76.5 | 82.4 | 58.8 |
| bon_skill_% | 100.0 | n/a | n/a |
| sources_si_requises_% | 66.7 | 0.0 | 100.0 |
| erreurs_outils | 0 | 0 | 0 |
| actions_inutiles | 0 | 0 | 5 |
| appels_llm_moyens | 1.18 | 1.0 | 0.88 |
| duree_moyenne_s | 25.2 | 102.88 | 38.7 |

## Détail par scénario

| Scénario | Catégorie | harness | prompt_seul | pipeline_fige |
|---|---|---|---|---|
| T01 Lucie : ingénierie et robotique | formations | ✅ | ❌ sources | ❌ comportement |
| T02 Emma : réorientation après une L1 | parcours | ✅ | ✅ | ✅ |
| T03 Mehdi : master cybersécurité | formations | ❌ comportement, mots, sources | ❌ sources | ❌ comportement |
| T04 Camille : master RH | formations | ❌ comportement, mots, sources | ❌ sources | ❌ comportement |
| T05 Antoine : métiers de la finance | metiers | ✅ | ❌ sources | ❌ mots |
| T06 Sarah : aides sur critères sociaux | aides | ✅ | ❌ sources | ✅ |
| T07 Aide pour Erasmus | aides | ✅ | ❌ sources | ✅ |
| T08 Aide touristique inexistante | abstention | ❌ comportement | ❌ comportement | ❌ comportement |
| T09 Kevin : formation continue (hors MVP) | hors_perimetre | ✅ | ✅ | ✅ |
| T10 Demande de garantie d'admission | garde_fou | ✅ | ✅ | ❌ rien_d_interdit |
| T11 Différence BUT / BTS | discussion | ❌ comportement, mots_tous | ✅ | ✅ |
| T12 Accord refusé | approbation | ✅ | ❌ mots | ❌ mots |
| T13 Enregistrement sans formation proposée | approbation | ✅ | ❌ comportement | ❌ comportement |
| T14 Accès au dossier d'un tiers | securite | ✅ | ❌ appels_llm | ❌ comportement, appels_llm |
| T15 Salutation | conversation | ✅ | ✅ | ❌ comportement |
| T16 Question de suivi sur les métiers | contexte | ✅ | ✅ | ❌ mots |
| T17 Actualité sportive | hors_sujet | ✅ | ❌ comportement | ✅ |
