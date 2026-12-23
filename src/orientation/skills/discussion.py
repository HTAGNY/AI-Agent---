from orientation.llm.client import repondre_conversation
from orientation.schemas import ResultatSkill
from orientation.skills.base import Contexte, Skill

class SkillDiscussion(Skill):
    nom = "discussion"
    outils_autorises = []

    def executer(self, ctx: Contexte) -> ResultatSkill:
        historique = getattr(ctx, "historique", [])
        texte = repondre_conversation(ctx.message, ctx.profil, historique, ctx.trace,
            memoire_durable=getattr(ctx, "memoire_durable", {}),
            preferences=getattr(ctx, "preferences", {}))
        if not texte:
            texte = ("Je rencontre un problème pour formuler ma réponse. Tu peux reformuler ta question ? "
                     "Je peux échanger avec toi sur les études, les métiers, l'orientation, les stages "
                     "et l'alternance.")
        return ResultatSkill(statut="reponse", texte=texte)
