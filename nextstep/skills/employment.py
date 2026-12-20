from nextstep.skills.base import Skill
from nextstep.models import SkillResult
from nextstep.knowledge.guidance import get_grounded_guidance


class EmploymentSkill(Skill):
    name = "job_application"

    def run(self, request):
        profile = request.profile
        context_bits = []
        if profile.education_level:
            context_bits.append(f"formation : {profile.education_level}")
        if profile.current_status or profile.situation:
            context_bits.append(f"situation : {profile.current_status or profile.situation}")
        if profile.target_sector:
            context_bits.append(f"secteur visé : {profile.target_sector}")
        if profile.preferred_contract:
            context_bits.append(f"contrat : {profile.preferred_contract}")
        if profile.location_region:
            context_bits.append(f"région : {profile.location_region}")
        if profile.skills:
            context_bits.append("compétences : " + ", ".join(profile.skills[:10]))
        personalized = (" J'ai pris en compte " + ", ".join(context_bits) + ".") if context_bits else ""
        summary = "Nous allons structurer ta recherche et valoriser tes expériences : projets, stages, jobs étudiants et engagements." + personalized
        steps = [
            "Cible 2 ou 3 intitulés de poste cohérents avec ta formation et tes compétences.",
            "Prépare un CV orienté résultats avec tes projets, stages, outils et réalisations concrètes.",
            "Repère des offres récentes et vérifie les missions, compétences et critères réellement demandés.",
            "Adapte ton CV et rédige un message court et personnalisé pour chaque candidature.",
            "Tiens un tableau de suivi et relance de façon professionnelle lorsque c'est pertinent.",
        ]
        rag_answer, sources = get_grounded_guidance(
            request.message,
            profile,
            domain="insertion professionnelle et recherche de premier emploi ou alternance",
            fallback_query=request.message + " premier emploi alternance CV candidature",
        )
        if rag_answer:
            summary = rag_answer
        missing = not profile.skills and not profile.goals and not profile.target_sector
        return SkillResult(
            skill=self.name,
            summary=summary,
            steps=steps,
            sources=sources,
            needs_clarification=missing,
            clarification_question="Quel type de poste recherches-tu (alternance, stage, CDD ou CDI) et quelles expériences ou compétences souhaites-tu valoriser ?" if missing else None,
        )
