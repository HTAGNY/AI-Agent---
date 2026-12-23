"""Skill de repli : échange libre sur les études, sans source documentaire.

Comme la réponse n'est appuyée sur aucune fiche, le code vérifie qu'elle ne contient
ni chiffre précis ni promesse, et l'étiquette comme « réponse générale ».
"""
from orientation.guardrails.regles import verifier_reponse_non_sourcee
from orientation.llm.client import repondre_conversation
from orientation.schemas import ResultatSkill
from orientation.skills.base import Contexte, Skill

ETIQUETTE = "ℹ️ Réponse générale, non vérifiée par une source officielle : pense à vérifier sur onisep.fr."
REPLI = ("Je n'ai pas d'information fiable et précise sur ce point. Pour une réponse vérifiée, consulte "
         "onisep.fr (formations et métiers), parcoursup.fr ou monmaster.gouv.fr (candidatures), "
         "ou parles-en à ton professeur principal ou au Psy-EN de ton établissement.")
INDISPONIBLE = ("Je rencontre un problème pour formuler ma réponse. Tu peux reformuler ta question ? "
                "Je peux t'aider sur les formations, les métiers, les aides étudiantes et ton parcours.")


class SkillDiscussion(Skill):
    nom = "discussion"
    outils_autorises = []

    def executer(self, ctx: Contexte) -> ResultatSkill:
        texte = repondre_conversation(ctx.message, ctx.profil, getattr(ctx, "historique", []), ctx.trace,
                                      memoire_durable=getattr(ctx, "memoire_durable", {}),
                                      preferences=getattr(ctx, "preferences", {}))
        if not texte:                                   # LLM indisponible
            return ResultatSkill(statut="erreur", texte=INDISPONIBLE)
        problemes = verifier_reponse_non_sourcee(texte)
        if problemes:                                   # chiffre inventé ou promesse : on n'affiche pas
            ctx.trace.append({"type": "garde_fou_sortie", "skill": self.nom, "problemes": problemes})
            return ResultatSkill(statut="abstention", texte=REPLI)
        return ResultatSkill(statut="reponse", texte=f"{texte}\n\n{ETIQUETTE}")