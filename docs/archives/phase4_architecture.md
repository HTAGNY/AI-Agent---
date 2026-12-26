# Phase 4 — Accompagnement métier et RAG contextualisé

## Objectif
Réduire les réponses trop génériques en faisant intervenir la recherche documentaire locale dans chacun des quatre skills, tout en conservant une réponse de secours déterministe si Ollama ou l'index n'est pas disponible.

## Fonctionnement
1. Le routeur sélectionne le domaine ; les formulations liées au déménagement et au changement d'adresse sont désormais reconnues comme administratives.
2. Le skill prépare une réponse métier et des étapes adaptées à l'intention.
3. `knowledge.guidance` construit un contexte à partir des seuls champs de profil utiles (situation, formation, secteur, contrat, région, objectifs et compétences).
4. Si l'API locale Ollama répond, le RAG récupère les passages avec une requête enrichie par le domaine et le profil, puis Qwen formule une réponse fondée sur ces passages.
5. Les sources affichées correspondent aux passages réellement récupérés. Si la recherche RAG échoue, le skill conserve ses étapes déterministes et utilise les liens du catalogue local.
6. Le graphe ajoute les étapes et la question de clarification au message final.

## Parcours administratif : déménagement
Le cas « je viens de déménager / nouvelle adresse » dispose maintenant d'un parcours dédié : CAF (si concerné), Assurance maladie, impôts, banque/mutuelle/assurance et employeur ou établissement d'études. Une question de suivi distingue le changement de département et la perception d'une aide au logement. Les étapes sont indicatives : l'utilisateur doit confirmer les modalités sur le portail de chaque organisme.

## Contrôle et limites
- L'API Ollama est vérifiée avec un délai court avant d'engager une génération ; l'absence du serveur n'empêche pas l'assistant de répondre.
- `NEXTSTEP_LIVE_RAG=true` active le RAG ; `false` désactive la génération et conserve le catalogue de liens.
- Les champs du profil utilisés pour la personnalisation sont bornés et non sensibles. Le système ne demande pas d'adresse exacte ni de numéro administratif.
- Les sources du catalogue sont des liens de référence ; elles ne constituent pas une preuve de fraîcheur. Les faits doivent être revérifiés auprès de l'organisme officiel.
- La génération Ollama en direct et l'exactitude factuelle des réponses ne sont pas validées par les tests unitaires hors connexion.
