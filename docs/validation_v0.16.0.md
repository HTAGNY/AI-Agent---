# Validation v0.16.0

## Contrôles effectués
- Compilation Python des modules modifiés.
- Validation JSON des fichiers de données.
- Tests unitaires et d'intégration automatisés : **45 passed**.
- Tests spécifiques : filtre strict Île-de-France, exclusion d'une spécialité refusée, préférences persistantes.
- Vérification du fonctionnement du workflow avec LLM simulé (les tests ne dépendent pas d'Ollama).

## Limites à connaître
- Le modèle `qwen2.5:3b` n'a pas été exécuté dans cet environnement : son comportement conversationnel doit être vérifié sur le poste qui héberge Ollama.
- Les nouvelles références ajoutées au registre ne sont pas toutes des jeux de données importés. Leur statut reste explicitement `reference_a_importer` ; un import/connecteur et un contrôle de licence sont nécessaires avant exploitation.
- Le catalogue local de formations reste très réduit. Pour le scénario BUT Sciences des Données + Île-de-France, l'agent doit maintenant s'abstenir si aucune formation Data correspondante n'est réellement présente, au lieu de recommander Toulouse ou un BTS sans rapport.
- Le système ne garantit pas l'absence absolue d'hallucinations. Il réduit les cas connus par filtrage déterministe, preuves locales et abstention.

## Audit final
La suite automatisée disponible est verte. La validation LLM en conditions réelles (Ollama + Qwen) et l'import complet des référentiels nationaux restent des validations d'environnement/données à effectuer après livraison.
