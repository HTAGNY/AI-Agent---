# Validation NEXT STEP v0.13.0

- Périmètre aligné sur Project 1 / Academic Advising et le MVP défini dans `docs/01_besoin.md`.
- Ordonnancement LangGraph conservé : garde_fous → approbation → analyser → verifier → executer → repondre.
- Skills actifs : formations, metiers, aides, parcours, discussion, suivi.
- Skills hors MVP supprimés : emploi, stages, alternance autonome, administratif général.
- Procédures directement liées aux aides étudiantes conservées dans le Skill `aides`.
- Profil et historique local conservés; duplication automatique des messages dans les faits durables supprimée.
- Modèle par défaut : qwen2.5:3b.
- Compilation et tests : 17 tests réussis.
- Audit structurel : réussi.
- Données locales : 10 formations, 13 métiers, 14 fiches d'aides.
- Non validé ici : qualité conversationnelle réelle avec Ollama/Qwen; actualité des fiches; intégration exhaustive des référentiels externes; offres temps réel (hors MVP).
