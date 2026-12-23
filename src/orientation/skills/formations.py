from typing import Optional

from orientation.schemas import ResultatSkill
from orientation.skills.base import Contexte, Skill

NIVEAU_VERS_ENTREE = {"bac+2": "bac+2", "bac+3": "bac+3", "bac+4": "bac+3", "bac+5": "bac+3"}


class SkillFormations(Skill):
    nom = "formations"
    outils_autorises = ["rechercher_formations", "rechercher_aides"]

    def precondition(self, ctx: Contexte) -> Optional[str]:
        if not ctx.profil.centres_interet:
            return "Quel domaine t'intéresse ? (informatique, droit, santé, commerce, RH...)"
        if ctx.profil.niveau is None:
            return "Tu es en quelle classe ou année d'études actuellement ?"
        return None

    def executer(self, ctx: Contexte) -> ResultatSkill:
        p = ctx.profil
        entree = NIVEAU_VERS_ENTREE.get(p.niveau, "bac")
        formations = ctx.appeler_outil("rechercher_formations", {
            "domaine": p.centres_interet[0], "region": p.region, "niveau_entree": entree, "session": ctx.session})
        passages = ctx.appeler_outil("rechercher_aides", {"question": ctx.message, "domaine": "formations", "limite": 3})
        if not formations and not passages:
            return ResultatSkill(statut="abstention", texte=(
                "Je n'ai trouvé aucune formation correspondante dans mes données. "
                "Tu peux élargir ta recherche sur Parcoursup ou Mon Master."))
        lignes = [f"- **{f.nom}** ({f.type}) à {f.ville}" + (" — alternance possible" if f.alternance else "") for f in formations]
        lignes.extend(p.texte for p in passages)
        sources = {f.source_url for f in formations}
        sources.update(p.url for p in passages if p.url)
        texte = "Voici des pistes et repères de formation :\n" + "\n".join(lignes)
        if formations:
            texte += "\n\nTu veux que je les enregistre dans ton suivi ?"
        return ResultatSkill(statut="reponse", texte=texte, sources=sorted(sources),
                             ids=[f.id for f in formations],
                             action=({"outil": "enregistrer_favoris", "args": {"session": ctx.session, "formation_ids": [f.id for f in formations]}} if formations else None))