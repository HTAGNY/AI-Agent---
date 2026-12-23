# Validation NEXT STEP v0.12.0

## Résultats locaux
- Compilation Python : réussie.
- Tests automatisés : 15 réussis.
- Audit structurel : réussi.
- Catalogue livré : 10 formations, 13 métiers, 14 fiches documentaires d'aides.
- Skills enregistrés : 10.
- Modèle par défaut : `qwen2.5:3b`.

## Périmètre non validé dans cet environnement
- Appel réel à Ollama / Qwen 2.5 3B.
- Qualité sémantique de toutes les réponses générées.
- Actualité des informations sur les sites sources.
- Import complet des catalogues ONISEP, Parcoursup, ROME et RNCP.
- Flux d'offres d'emploi ou de stages en temps réel.

Les catalogues officiels complets sont référencés dans `data/sources/` et `docs/sources_donnees_et_recette.md`, mais ne sont pas inclus comme données exhaustives dans cette archive.
