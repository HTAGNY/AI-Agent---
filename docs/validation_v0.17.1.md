# Validation technique — NEXT STEP v0.17.1

## Périmètre de cette révision
- Normalisation du jeu de scénarios d'évaluation : tous les cas possèdent désormais le même schéma (`id`, `split`, `categorie`, `description`, `turns`, `attendu`).
- Ajout de trois scénarios de test portant sur les étudiants internationaux, une formation de santé réglementée et les demandes de salaire régional.
- Ajout d'un test automatique de conformité du jeu d'évaluation.
- Mise à jour du diagramme d'architecture pour refléter les composants réellement présents dans NEXT STEP.

## Jeu de scénarios
- 37 scénarios annotés au total.
- 17 scénarios de développement.
- 20 scénarios de test.
- Les scénarios de test sont distincts des scénarios de développement et ne doivent pas servir à régler les règles de routage.

## Résultats techniques observés dans l'environnement de revue
- Tests automatisés : 51 réussis (pytest).
- Validation JSON : incluse dans les tests et le script d'audit.
- Évaluation comparative en direct avec Qwen 2.5:3b : non exécutée dans cet environnement.

## Attention sur les résultats expérimentaux
Le rapport `evaluation/results/report.md` livré avec v0.17.0 correspond à une exécution antérieure avec Gemma 3:4b et 17 scénarios de test. Il est conservé comme historique, mais ne constitue pas le résultat de cette révision. Après installation locale d'Ollama et du modèle configuré, exécuter :

```powershell
ollama pull qwen2.5:3b
ollama serve
# dans un autre terminal, depuis la racine du projet
python evaluation/run_evaluation.py --split test
```

Puis lancer l'évaluation sur le jeu de développement si nécessaire :

```powershell
python evaluation/run_evaluation.py --split dev
```

Ne pas utiliser `--simule` pour produire les résultats académiques : ce mode vérifie uniquement le fonctionnement du script et ses chiffres n'ont aucune valeur expérimentale.

## Limites non levées
- La qualité des réponses réelles de Qwen doit être évaluée sur la machine cible.
- Les catalogues locaux ne sont pas exhaustifs et les référentiels nationaux ne sont pas tous importés.
- Une suite de tests verte ne démontre ni l'absence d'hallucinations ni la conformité juridique complète.
- Les contributions individuelles, la revue des sources et la démonstration vidéo doivent être complétées par l'équipe.
