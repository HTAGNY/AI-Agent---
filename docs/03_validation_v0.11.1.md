# NEXT STEP v0.11.1 — validation et correction conversationnelle

## Changements
- Modèle Ollama par défaut : `qwen2.5:3b`, surcharge possible via `OLLAMA_MODEL`.
- Une réponse courte à une clarification (ex. « informatique ») est interprétée côté code.
- Le Skill ayant posé la question est conservé pendant la réponse suivante, même si le LLM classe le mot isolé comme hors sujet.
- Si la sortie JSON du LLM est invalide pendant une clarification, un fallback déterministe traite la réponse courte.
- Les réponses de domaine et de niveau sont fusionnées au profil existant sans effacer les informations déjà enregistrées.

## Contrôles effectués
- Compilation Python : réussie.
- Tests automatisés : 9 réussis.
- Le test réel LangGraph + Ollama n'a pas pu être exécuté dans l'environnement de construction (dépendances non installables hors ligne). Il reste à effectuer sur le poste de développement.

## Test manuel conseillé
1. Demander « Je cherche une formation ».
2. Répondre « Informatique » à la clarification du domaine.
3. Vérifier que NEXT STEP conserve le domaine et demande uniquement le niveau si nécessaire.
4. Répondre « Bac+2 » et vérifier que la recherche démarre sans redemander le domaine.
