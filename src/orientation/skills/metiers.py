from orientation.schemas import ResultatSkill
from orientation.skills.base import Contexte, Skill


class SkillMetiers(Skill):
    nom = "metiers"                           # sans accent : doit correspondre à Analyse et à SKILLS
    outils_autorises = ["rechercher_metiers", "rechercher_aides"]  # exactement le nom enregistré dans outils.py

    # Pas de precondition : la question seule suffit pour chercher un métier.
    # Celle héritée de Skill renvoie déjà None.

    def executer(self, ctx: Contexte) -> ResultatSkill:
        # on ajoute les centres d'intérêt du profil pour mieux chercher
        question = ctx.message + " " + " ".join(ctx.profil.centres_interet)
        metiers = ctx.appeler_outil("rechercher_metiers", {"question": question})
        passages = ctx.appeler_outil("rechercher_aides", {"question": question, "domaine": "metiers", "limite": 3})

        if not metiers and not passages:   # ABSTENTION : pas de fiche = pas de métier inventé
            return ResultatSkill(statut="abstention", texte=(
                "Je n'ai pas de fiche métier correspondante dans mes données. "
                "Tu peux explorer les fiches métiers sur onisep.fr."))

        lignes = [f"- **{m.nom}** : {m.description}\n  Compétences : {', '.join(m.competences)}" for m in metiers]
        preuves = "\n\n".join(p.texte for p in passages)
        if preuves:
            lignes.append("\nRepères sur les missions et les parcours :\n" + preuves)
        sources = {m.source_url for m in metiers}
        sources.update(p.url for p in passages if p.url)
        return ResultatSkill(statut="reponse", texte="Voici des pistes métiers :\n" + "\n".join(lignes), sources=sorted(sources))