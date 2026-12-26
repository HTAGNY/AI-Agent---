# Phase 5 — Suivi concret des actions (v0.6.0)

## Objectif
Transformer les recommandations en petites actions que le jeune peut enregistrer, suivre et marquer comme terminées, sans exécuter de démarche à sa place.

## Fonctionnalités
- Enregistrement manuel d'une liste d'étapes proposée par NEXT STEP.
- Persistance locale SQLite.
- Liste des actions et état terminé / à faire dans la barre latérale Streamlit.
- Déduplication d'une même action dans une même session.
- Isolation stricte par `session_id` pour la consultation, la modification et la suppression.
- Les actions ne sont enregistrées qu'après clic explicite sur « Ajouter ces étapes à mon suivi ».

## Utilisation
1. Lance `python -m streamlit run nextstep/ui/app.py`.
2. Pose une question qui génère des étapes.
3. Clique sur « Ajouter ces étapes à mon suivi » sous la réponse.
4. Coche les actions terminées dans « Mon suivi d'actions ».

## Limites
- Stockage local non chiffré, prévu pour une démonstration mono-utilisateur.
- L'identifiant de session Streamlit est temporaire : le suivi n'est pas encore récupérable entre deux nouvelles sessions navigateur.
- Pas de dates d'échéance, notifications, synchronisation cloud ni exécution automatique.
- Les actions sont des propositions : l'utilisateur reste responsable de vérifier les informations et d'effectuer ses démarches sur les sites officiels.
