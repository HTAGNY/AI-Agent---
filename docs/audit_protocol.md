# Agent auditeur final
L'auditeur vérifie indépendamment : présence des fichiers essentiels, au moins 20 scénarios répartis dev/test, présence des sources et méthode, guardrails, baseline, protocole d'évaluation et passage de tous les tests automatisés.

- `ACCEPTED` : contrôles automatiques satisfaits.
- `REJECTED` : contrôles non satisfaits, motifs détaillés et retour en correction.

L'audit automatique ne vaut pas validation juridique, RGPD, sécurité, accessibilité ou métier. La revue humaine de toutes les sources et la démonstration sur une machine propre restent obligatoires.
