from nextstep.skills.base import Skill
from nextstep.models import SkillResult
from nextstep.knowledge.guidance import get_grounded_guidance


class SocialSupportSkill(Skill):
    name = "social_support_finder"

    def run(self, request):
        summary = (
            "Je peux t'aider à repérer les dispositifs à examiner et les organismes compétents. "
            "Je ne peux pas confirmer ton éligibilité : elle dépend de l'étude officielle de ta situation."
        )
        steps = [
            "Définis le besoin prioritaire : logement, ressources, mobilité, santé ou accompagnement.",
            "Identifie l'organisme compétent (par exemple CAF, Mission Locale ou France Travail selon le besoin).",
            "Vérifie les conditions et les simulateurs sur le site officiel avant de déposer une demande.",
            "Prépare les justificatifs uniquement sur le portail officiel et conserve le suivi de ta demande.",
        ]
        rag_answer, sources = get_grounded_guidance(
            request.message,
            request.profile,
            domain="aides et accompagnement social des jeunes en France",
            fallback_query=request.message + " aides jeunes CAF Mission Locale accompagnement",
        )
        if rag_answer:
            summary = rag_answer
        return SkillResult(
            skill=self.name,
            summary=summary,
            steps=steps,
            sources=sources,
            needs_clarification=True,
            clarification_question="Ton besoin prioritaire concerne-t-il le logement, les ressources, la mobilité ou un accompagnement vers l'emploi ?",
        )
