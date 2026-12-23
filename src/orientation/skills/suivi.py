from typing import Optional

from orientation.knowledge.catalogue import charger_formations
from orientation.schemas import ResultatSkill
from orientation.skills.base import Contexte, Skill


class SkillSuivi(Skill):
    nom = "suivi"
    outils_autorises = ["enregistrer_favoris"]

    def precondition(self, ctx: Contexte) -> Optional[str]:
        if not ctx.derniers_resultats:
            return "Je n'ai pas encore de formations à enregistrer. Veux-tu que je te propose des pistes ?"
        return None

    def executer(self, ctx: Contexte) -> ResultatSkill:
        # Le skill N'EXÉCUTE PAS l'enregistrement : il le PROPOSE et attend l'accord.
        ids = ctx.derniers_resultats
        noms = {f.id: f"{f.nom} ({f.ville})" for f in charger_formations()}
        return ResultatSkill(
            statut="approbation",
            texte="Je vais enregistrer ces formations dans ton suivi :\n"
                  + "\n".join(f"- {noms.get(i, i)}" for i in ids) + "\n\nTu confirmes ? (oui / non)",
            action={"outil": "enregistrer_favoris", "args": {"session": ctx.session, "formation_ids": ids}},
        )