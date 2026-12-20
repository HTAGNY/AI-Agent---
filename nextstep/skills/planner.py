from nextstep.skills.base import Skill
from nextstep.models import SkillResult
from nextstep.knowledge.guidance import get_grounded_guidance


class ActionPlannerSkill(Skill):
    name = "personal_action_planner"

    def run(self, request):
        summary = "Voici un plan de départ que nous pourrons adapter à tes priorités et à ton calendrier."
        steps = [
            "Choisis un objectif prioritaire et formule-le de manière concrète.",
            "Découpe cet objectif en petites actions réalisables et identifie l'organisme ou le recruteur concerné.",
            "Rassemble les informations nécessaires sans partager de données sensibles dans la conversation.",
            "Réalise la démarche sur le site officiel ou prépare la candidature correspondante.",
            "Fais le point sur ce qui a été réalisé et définis la prochaine action.",
        ]
        rag_answer, sources = get_grounded_guidance(
            request.message,
            request.profile,
            domain="plan d'action personnalisé pour un jeune adulte",
            fallback_query=request.message + " accompagnement étapes plan action",
        )
        if rag_answer:
            summary = rag_answer
        return SkillResult(skill=self.name, summary=summary, steps=steps, sources=sources)
