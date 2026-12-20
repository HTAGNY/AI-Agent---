# Phase 3 — Profil utilisateur et accompagnement conversationnel

## Objectif
Faire évoluer NEXT STEP d'un assistant qui répond à une question isolée vers un assistant qui tient compte d'un profil volontairement renseigné et construit progressivement un accompagnement.

## Nouveautés
- Profil non sensible enrichi : tranche d'âge, situation, formation, secteur visé, contrat recherché, région, objectifs et compétences.
- Fusion des informations : une valeur vide dans le formulaire ne supprime pas une information déjà connue ; les objectifs et compétences sont fusionnés sans doublons.
- Persistance SQLite par identifiant de session, avec migration douce de l'ancien schéma `learner_state`.
- Questions de clarification ciblées selon le domaine (emploi, administratif, aides sociales).
- Interface Streamlit avec identifiant de session distinct par session utilisateur et champs de profil facultatifs.
- Timeout Ollama par défaut porté à 180 secondes, cohérent avec les tests CPU de génération observés pendant la phase précédente.

## Cycle de traitement
1. Le routeur identifie un domaine parmi les compétences autorisées.
2. Le graphe charge le profil déjà associé à la session.
3. Les informations nouvellement fournies sont fusionnées avec le profil existant.
4. Le profil enrichi est sauvegardé localement dans SQLite.
5. Le skill spécialisé prépare une réponse et demande les précisions manquantes pertinentes.
6. Le résultat conserve une trace d'exécution et les sources lorsqu'elles existent.

## Protection des données
Le profil est facultatif et limité à des informations utiles à l'orientation. L'interface rappelle de ne pas saisir de mot de passe, numéro de sécurité sociale, coordonnées bancaires, adresse précise ou pièce d'identité. Le prototype ne réalise aucune décision d'éligibilité et ne soumet aucune démarche officielle.

## Limites
- Les skills sont des handlers spécialisés déterministes ; ils ne sont pas encore des agents LLM autonomes distincts.
- La mémoire est limitée au profil de session, pas à une mémoire conversationnelle complète.
- Les données du profil sont stockées localement en SQLite sans chiffrement applicatif dans ce prototype.
- La qualité des recommandations dépend toujours du catalogue documentaire et de la fraîcheur des sources.
- Le RAG a été validé séparément en phase 2 ; son intégration systématique dans chaque skill et son évaluation de bout en bout restent à faire.
