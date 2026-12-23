from orientation.schemas import ResultatSkill
from orientation.skills.base import Contexte, Skill

LIBELLES_NIVEAU = {"terminale_generale": "Terminale générale", "terminale_techno": "Terminale technologique",
                   "terminale_pro": "Terminale professionnelle", "bac+1": "Bac +1", "bac+2": "Bac +2",
                   "bac+3": "Bac +3", "bac+4": "Bac +4", "bac+5": "Bac +5"}


class SkillParcours(Skill):
    nom = "parcours"
    outils_autorises = []
    def executer(self, ctx: Contexte) -> ResultatSkill:
        p = ctx.profil
        manque = []
        if not p.niveau: manque.append("ton niveau actuel")
        if not p.centres_interet: manque.append("les domaines qui t'intéressent")
        if manque:
            return ResultatSkill(statut="clarification", texte="Pour réfléchir à ton parcours, peux-tu préciser "+" et ".join(manque)+" ?")
        return ResultatSkill(statut="reponse", texte=(f"Tu es actuellement au niveau **{LIBELLES_NIVEAU.get(p.niveau, p.niveau)}** et tes centres d'intérêt sont : **{', '.join(p.centres_interet)}**. "
            "On peut comparer plusieurs trajectoires : poursuite d'études, formation professionnalisante, alternance ou réorientation. "
            "Pour construire une proposition réaliste, il faudra aussi tenir compte de tes résultats, de ta mobilité et des prérequis des formations. "
            "Les admissions et passerelles doivent être confirmées auprès des établissements."),
            sources=["https://www.onisep.fr/", "https://www.parcoursup.gouv.fr/", "https://www.monmaster.gouv.fr/"])
