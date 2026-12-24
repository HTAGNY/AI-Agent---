# Diagnostic technique — v0.15.0

## Modifications
Les réponses Formations et Métiers passent désormais par le service de rédaction Qwen avec un contexte composé des enregistrements structurés et des passages documentaires récupérés. Les sources restent assemblées par le code à partir des enregistrements utilisés. Si Ollama ne répond pas, le Skill conserve un repli déterministe.

La recherche de formations corrige le cas `alternance=False`, déduplique les identifiants et conserve la priorité géographique. Le catalogue est également dédoublonné au chargement. Le script d'import national écrit désormais dans le `data/` du dépôt.

## État des données constaté dans l'archive
- Formations structurées : 9 enregistrements uniques après dédoublonnage.
- Métiers structurés : 11 enregistrements uniques après dédoublonnage.
- Fiches documentaires formations : 10 fichiers JSON.
- Fiches documentaires métiers : 21 fichiers JSON.
- Fiches documentaires aides : 27 fichiers JSON.

Ces nombres ne signifient pas que les référentiels nationaux sont importés intégralement. Les catalogues structurés sont encore des échantillons indicatifs. Les fiches documentaires sont des repères thématiques et non des offres exhaustives.

## Limites de validation
- Compilation syntaxique de tous les fichiers Python : réussie.
- Chargement des catalogues et contrôle du filtre `alternance=False` : réussi dans l'environnement de revue.
- Suite pytest complète : non exécutée, car les dépendances `langgraph` et `ollama` ne sont pas installées dans l'environnement de revue et l'accès réseau nécessaire à leur installation n'était pas disponible.
- Aucune requête réelle à Qwen/Ollama n'a été exécutée dans cet environnement. La qualité de génération doit donc être confirmée sur le poste local avec `qwen2.5:3b`.

## Évaluation existante
Le rapport `evaluation/results/report.md` indique `gemma3:4b`. Il ne doit pas être présenté comme une mesure de performance de `qwen2.5:3b`. Il faudra relancer l'évaluation après installation et démarrage du modèle cible.
