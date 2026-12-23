# ADR-001 — Choix de l’architecture d’orchestration de l’agent IA
Workflow guidé (graphe explicite + Skills)

## 1. Contexte

Notre projet consiste à développer un agent IA d’orientation scolaire et professionnelle destiné aux lycéens et étudiants, de la Terminale au Bac+5.

L’agent doit notamment proposer trois fonctionnalités principales sous forme de Skills réutilisables :
- **Skill 1 :** recherche et comparaison de formations ;
- **Skill 2 :** exploration des métiers et des débouchés ;
- **Skill 3 :** recherche d’aides financières avec un système RAG sourcé et une capacité d’abstention.

Le projet doit respecter plusieurs contraintes techniques :
- Utiliser des LLM open source ou adaptés à un usage académique, avec une inférence locale via Ollama ou un accès en ligne via Google AI SDK (Gemini, Vertex AI).
- Privilégier des composants open source lorsque cela est possible.
- Garantir une architecture modulaire et reproductible dans un environnement standard.
- Disposer d'au moins trois Skills réutilisables.
- Mettre en place des interfaces d'outils validées, une gestion explicite de l'état et du workflow, des limites d'exécution, une gestion des erreurs et des traces inspectables.
- Proposer une interface de démonstration claire (web, desktop ou CLI).

Compte tenu de ces contraintes, nous devons choisir une architecture qui garantit la maîtrise du déroulement de l'agent, la fiabilité des réponses et la traçabilité des actions.

## 2. Options étudiées

- **Option 1 — Agent autonome (boucle ReAct) :** le LLM choisit librement les outils à appeler et détermine les étapes à exécuter en fonction des résultats obtenus. - écartée car imprévisible et peu fiable avec un petit modèle local
- **Option 2 — Workflow guidé (graphe explicite + Skills) :** le code définit les étapes du processus et contrôle les décisions du LLM, l'exécution des Skills et la validation des résultats. **Retenue.**
- **Option 3 — Architecture multi-agents :** un agent superviseur coordonne plusieurs agents spécialisés dans différents domaines.

## 3. Décision

Nous retenons **l'option 2 : le workflow guidé avec un graphe explicite et des Skills réutilisables**.

Le déroulement implémenté et conservé dans cette version est défini et contrôlé par notre code selon les étapes suivantes :

1. **Garde-fous :** vérifier que la demande respecte le périmètre et les règles de sécurité.
2. **Compréhension :** analyser la demande et identifier les informations utiles concernant l'utilisateur.
3. **Choix du Skill :** sélectionner la fonctionnalité adaptée à la demande.
4. **Vérification des préconditions :** vérifier que les informations nécessaires à l'exécution sont disponibles.
5. **Exécution :** lancer le Skill sélectionné et ses outils.
6. **Validation :** contrôler les résultats, les sources et la conformité des informations obtenues.
7. **Réponse :** formuler une réponse claire, personnalisée et sourcée.

Le LLM interviendra uniquement à des étapes précises : classification de la demande, extraction des informations utiles et rédaction de la réponse. Ses sorties seront validées avant d'être utilisées par le système.

Des boucles limitées pourront être intégrées dans certains Skills, par exemple pour reformuler une recherche au maximum deux fois si aucun résultat pertinent n'est trouvé.

## 4. Conséquences

**Avantages :**
- Meilleur contrôle du comportement de l'agent et de l'enchaînement des étapes.
- Réduction des risques d'actions imprévues et de réponses non vérifiées.
- Meilleure traçabilité grâce à des étapes explicites et des traces d'exécution inspectables.
- Validation des sorties du LLM avant leur utilisation.
- Gestion plus simple des erreurs, des limites d'exécution et des cas d'abstention.
- Architecture modulaire facilitant l'ajout, la modification et la réutilisation des Skills.
- Meilleure maîtrise des données personnelles et des actions nécessitant le consentement de l'utilisateur.

**Inconvénients et compromis acceptés :**
- Développement initial plus long, car le workflow doit être défini et implémenté.
- Moins de liberté laissée au LLM pour improviser des stratégies de résolution.
- Nécessité de maintenir et de faire évoluer explicitement le graphe lorsque de nouvelles fonctionnalités sont ajoutées.
- Risque de devoir adapter le workflow pour gérer certaines demandes complexes ou imprévues.

**Conclusion :**

Ce choix privilégie la fiabilité, la sécurité, la transparence et la maîtrise de l'exécution plutôt que l'autonomie maximale du LLM. Il est particulièrement adapté à notre agent d'orientation, car les informations fournies peuvent influencer les décisions scolaires, professionnelles et financières des utilisateurs. La validation des résultats et la possibilité de s'abstenir sont donc essentielles.

# ADR-002 : données structurées ou RAG

- le skill formations n'utilisera pas d'embeddings. Le RAG servira aux aides, et éventuellement aux descriptions de métiers.
Les formations sont des données structurées : ville, type de diplôme, domaine, taux d'accès. Pour « les BUT informatique à Toulouse », un filtre en code (ville == "Toulouse" and type == "BUT") est exact, rapide et vérifiable. Une recherche sémantique (« qui ressemble à ») pourrait vous ramener Bordeaux.
- Les aides et les descriptions de métiers sont du texte libre. Là, le RAG est utile : on cherche les passages dont le sens est proche de la question.
## Catalogues et préférences (évolution)

Les données sont désormais séparées par domaine : `data/processed/formations/catalogue_formations.json` et `data/processed/metiers/catalogue_metiers.json`. Les catalogues reprennent les enregistrements déjà présents dans la version précédente ; ils sont indicatifs et doivent être vérifiés auprès des plateformes et établissements. Les fiches d'aides restent dans `data/processed/aides/`.

Les préférences de recherche sont stockées dans `data/user_preferences.sqlite3`, avec une ligne par session. Elles peuvent inclure domaines, régions, types de formation, préférence d'alternance et modalités. Cette base est locale et exclue de Git. Les préférences régionales, de type et d'alternance influencent le classement des résultats de formation.

Skills supplémentaires : `alternance`, `stages` et `parcours`. Le Skill stages aide à structurer une recherche et une candidature, mais ne prétend pas consulter des offres en temps réel.


## Contexte conversationnel et profil (v0.11.2)

Le profil persistant et les 6 derniers tours utiles sont transmis au classifieur Qwen à chaque demande. Les nouvelles informations extraites sont fusionnées avec le profil existant; les valeurs absentes ne l'effacent pas. Le Skill `discussion` permet de répondre à une question de suivi ou de bifurquer vers un sujet connexe sans forcer le parcours initial. Il reste borné aux études, formations, métiers, aides, stages, alternance et insertion.

## Référentiels externes

Les sources officielles et leurs licences sont inventoriées dans `data/sources/sources_officielles.json`. Les catalogues JSON fournis restent un échantillon. Les exports ONISEP Idéo et ROME 4.0 ne sont pas intégrés en masse dans cette version; ils doivent être téléchargés puis préparés.
\n## Périmètre des Skills (MVP)\nLes Skills actifs sont `formations`, `metiers`, `aides`, `parcours`, `discussion` et `suivi`. Les services autonomes `emploi`, `stages`, `alternance` et `administratif` ont été retirés car ils dépassaient le périmètre MVP documenté. Les démarches liées à une aide restent traitées par `aides`.\n