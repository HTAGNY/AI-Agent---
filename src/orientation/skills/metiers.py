"""Skill métiers : présenter des métiers, leurs missions et leurs compétences, à partir des fiches.

Cas particulier : les questions de SALAIRE. Les fiches ne contiennent aucun chiffre de salaire
vérifié ; plutôt que d'en inventer un, le skill le dit et renvoie vers les sources de référence
(Data Emploi, Apec, grilles de cabinets), elles-mêmes décrites dans les fiches.
"""
import re

from orientation.knowledge.catalogue import normaliser
from orientation.schemas import ResultatSkill
from orientation.skills.base import Contexte, Skill

QUESTION_SALAIRE = r"\b(salaire|salaires|gagne|gagner|remunere|remuneration|paye|payee|touche|brut|net par mois)\b"


class SkillMetiers(Skill):
    nom = "metiers"                           # sans accent : doit correspondre à Analyse et à SKILLS
    outils_autorises = ["rechercher_metiers", "rechercher_aides"]  # exactement le nom enregistré dans outils.py

    # Pas de precondition : la question seule suffit pour chercher un métier.

    def executer(self, ctx: Contexte) -> ResultatSkill:
        # on ajoute les centres d'intérêt du profil pour mieux chercher
        question = ctx.message + " " + " ".join(ctx.profil.centres_interet)
        metiers = ctx.appeler_outil("rechercher_metiers", {"question": question})

        if re.search(QUESTION_SALAIRE, normaliser(ctx.message)):
            return self._repondre_salaire(ctx, metiers)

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

    def _repondre_salaire(self, ctx: Contexte, metiers: list) -> ResultatSkill:
        """Répond à une question de salaire SANS inventer de chiffre : on oriente vers les sources fiables."""
        ctx.trace.append({"type": "decision", "nom": "question_salaire"})
        references = ctx.appeler_outil("rechercher_aides", {"question": "salaire rémunération par métier",
                                                            "domaine": "metiers", "limite": 3})
        nom = metiers[0].nom if metiers else "ce métier"
        lignes = [f"Je n'ai pas de chiffre de salaire vérifié pour **{nom}** dans mes données, et je préfère "
                  "ne pas en inventer : un salaire dépend de la région, de l'entreprise, du diplôme et de l'expérience.",
                  "", "Tu trouveras des chiffres fiables et à jour ici :"]
        for p in references:
            premiere_phrase = p.texte.split(". ")[0].rstrip(".") + "."
            lignes.append(f"- **{p.titre}** : {premiere_phrase}")
        if metiers:
            lignes += ["", f"Pour rappel, le métier de {metiers[0].nom} : {metiers[0].description}"]
        sources = sorted({p.url for p in references if p.url} | {m.source_url for m in metiers[:1]})
        return ResultatSkill(statut="reponse", texte="\n".join(lignes), sources=sources)