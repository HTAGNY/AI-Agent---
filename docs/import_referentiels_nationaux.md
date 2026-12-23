# Import des référentiels nationaux

Lancer depuis la racine :
```powershell
python scripts/import_national_referentials.py
python -m pytest -q
python scripts/validate_project.py
```
Le script interroge l'API officielle data.gouv.fr, récupère les ressources ouvertes récentes des jeux Idéo, Parcoursup, ROME 4.0 et RNCP/RS, conserve les originaux dans `data/raw/` et crée des fiches sourcées dans `data/processed/formations/` et `data/processed/metiers/`.

## Limites de couverture
- Idéo et Parcoursup : catalogues d'offre de formation. Parcoursup 2027 est en cours de complétion au fil de janvier 2027; filtrer par campagne.
- RNCP : certifications et blocs de compétences, ce n'est pas un annuaire de sessions de formation ni une preuve qu'un établissement précis propose la certification.
- ROME : référentiel métiers/compétences. Les ressources ouvertes exportables sont récupérées; certains éléments du ROME sont servis par API France Travail et peuvent nécessiter un accès/format distinct.
- Data Emploi : API et jeux de données séparés. Les indicateurs salariaux et territoriaux doivent être intégrés à partir de leur API/dataset propre; ne pas assimiler salaire proposé à salaire constaté.
- Apec : rapports et données d'enquête sous conditions de réutilisation; pas d'aspiration automatisée.
- Michael Page : contenu éditorial propriétaire; pas de scraping massif. Utiliser uniquement les pages publiques autorisées et citer l'URL.
