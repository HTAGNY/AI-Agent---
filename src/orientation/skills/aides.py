from orientation.llm.client import rediger_depuis_sources
from orientation.schemas import ResultatSkill
from orientation.skills.base import Contexte, Skill


class SkillAides(Skill):
    nom = "aides"
    outils_autorises = ["rechercher_aides"]

    def executer(self, ctx: Contexte) -> ResultatSkill:
        passages = ctx.appeler_outil("rechercher_aides", {"question": ctx.message, "domaine": "aides"})
        if not passages:   # ABSTENTION : pas de source = pas de réponse inventée
            return ResultatSkill(statut="abstention", texte=(
                "Je n'ai pas trouvé d'information fiable sur ce point dans mes fiches officielles. "
                "Je préfère ne pas inventer : consulte service-public.fr ou le Crous de ton académie."))
        extraits = "\n\n".join(f"[{p.titre}] {p.texte}" for p in passages)
        texte = rediger_depuis_sources(ctx.message, extraits, ctx.trace)
        if texte is None:
            return ResultatSkill(statut="erreur", texte=(
                "J'ai retrouvé des documents pertinents, mais le service de rédaction est indisponible. "
                "Je préfère ne pas reformuler ces informations sans contrôle. Réessaie dans un instant."),
                sources=[])
        sources = sorted({f"{p.titre} — {p.organisme} (vérifié le {p.verifie_le}) {p.url}" for p in passages})
        return ResultatSkill(statut="reponse", texte=texte, sources=sources)