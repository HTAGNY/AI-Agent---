from nextstep.skills.base import Skill
from nextstep.models import SkillResult
from nextstep.knowledge.guidance import get_grounded_guidance


class AdministrativeSkill(Skill):
    name = "administrative_guidance"

    def run(self, request):
        message = request.message.lower()
        profile = request.profile
        moving = any(term in message for term in ("déménag", "nouvelle adresse", "changement d'adresse", "emménag"))
        if moving:
            summary = (
                "Après un déménagement, il n'existe pas une déclaration unique qui met automatiquement "
                "à jour tous tes organismes. Le plus sûr est de faire le point organisme par organisme, "
                "en commençant par ceux qui versent une aide ou gèrent tes droits."
            )
            steps = [
                "CAF : si tu perçois une aide, déclare le changement d'adresse dans ton espace personnel et vérifie si une nouvelle demande liée au logement est nécessaire.",
                "Assurance maladie (Ameli) : vérifie que ton adresse postale est à jour dans ton compte.",
                "Impôts : actualise ton adresse dans ton espace particulier, notamment pour le suivi de ton dossier fiscal.",
                "Banque, mutuelle, assurance et employeur ou établissement d'études : mets à jour tes coordonnées auprès de chaque organisme concerné.",
                "Service de réexpédition du courrier (facultatif) : envisage-le pour éviter de manquer un courrier pendant la transition.",
            ]
            clarification = "As-tu déménagé dans le même département ou dans un autre, et perçois-tu actuellement une aide au logement de la CAF ?"
        else:
            summary = (
                "Je vais t'aider à identifier l'organisme compétent, la démarche exacte et les justificatifs "
                "à préparer. Les formalités dépendent de l'organisme et de ta situation."
            )
            steps = [
                "Identifie l'organisme concerné et l'objectif précis de la démarche.",
                "Ouvre ton espace personnel ou la fiche officielle de cet organisme pour vérifier la procédure en vigueur.",
                "Prépare uniquement les justificatifs explicitement demandés sur le site officiel.",
                "Note la date de la demande et conserve l'accusé de réception ou la référence du dossier.",
                "En cas de blocage, contacte l'organisme ou un conseiller France Services.",
            ]
            clarification = "De quel organisme s'agit-il et quelle démarche veux-tu effectuer exactement ?"

        rag_answer, sources = get_grounded_guidance(
            request.message,
            profile,
            domain="démarches administratives en France",
            fallback_query=request.message + " démarches administratives organisme",
        )
        if rag_answer:
            summary = rag_answer
        elif not sources:
            summary += " Je n'ai pas trouvé de fiche suffisamment ciblée dans le catalogue local ; vérifie les informations directement auprès de l'organisme officiel."

        return SkillResult(
            skill=self.name,
            summary=summary,
            steps=steps,
            sources=sources,
            needs_clarification=True,
            clarification_question=clarification if not moving else clarification,
        )
