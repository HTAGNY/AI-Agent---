import re
from typing import Optional

from orientation.knowledge.catalogue import normaliser
from orientation.schemas import ResultatSkill
from orientation.skills.base import Contexte, Skill

NIVEAU_VERS_ENTREE = {"bac+2": "bac+2", "bac+3": "bac+3", "bac+4": "bac+3", "bac+5": "bac+3"}

# « Quelle différence entre un BUT et un BTS ? » : une question générale sur les diplômes,
# qui n'a besoin ni du domaine ni du niveau de l'étudiant (correction après le test T11).
DIPLOMES = r"\b(but|bts|licence|master|cpge|prepa|bachelor|ecole d.ingenieurs?|dut|deust|pass|las)\b"
QUESTION_GENERALE = r"\b(difference|differences|c.est quoi|qu.est.ce|comment (fonctionne|marche)|comparer|ou bien|plutot)\b"


# Diplôme cité dans la question -> mot qui figure dans le TITRE de sa fiche officielle
FICHE_DU_DIPLOME = {"but": "but", "dut": "but", "bts": "bts", "licence": "licence", "master": "master",
                    "cpge": "classes preparatoires", "prepa": "classes preparatoires",
                    "ecole d ingenieurs": "ingenieur", "ecole d ingenieur": "ingenieur", "pass": "sante", "las": "sante"}
SCORE_MIN_REPERES = 0.3   # en dessous, un repère « formation » est trop éloigné de la question pour être affiché


def diplomes_cites(message: str) -> list[str]:
    m = normaliser(message).replace("'", " ")
    return list(dict.fromkeys(FICHE_DU_DIPLOME[d] for d in FICHE_DU_DIPLOME if re.search(rf"\b{d}\b", m)))


def question_generale_sur_les_diplomes(message: str) -> bool:
    m = normaliser(message)
    return bool(re.search(QUESTION_GENERALE, m) and re.search(DIPLOMES, m))


class SkillFormations(Skill):
    nom = "formations"
    outils_autorises = ["rechercher_formations", "rechercher_aides"]

    def precondition(self, ctx: Contexte) -> Optional[str]:
        if question_generale_sur_les_diplomes(ctx.message):
            return None                      # pas besoin du profil pour expliquer un diplôme
        if not ctx.profil.centres_interet:
            return "Quel domaine t'intéresse ? (informatique, droit, santé, commerce, RH...)"
        if ctx.profil.niveau is None:
            return "Tu es en quelle classe ou année d'études actuellement ?"
        return None

    def executer(self, ctx: Contexte) -> ResultatSkill:
        if question_generale_sur_les_diplomes(ctx.message):
            return self._expliquer_diplomes(ctx)
        p = ctx.profil
        entree = NIVEAU_VERS_ENTREE.get(p.niveau, "bac")
        formations = ctx.appeler_outil("rechercher_formations", {
            "domaine": p.centres_interet[0], "region": p.region, "niveau_entree": entree, "session": ctx.session})
        passages = ctx.appeler_outil("rechercher_aides", {"question": ctx.message, "domaine": "formations", "limite": 3})
        passages = [p for p in passages if p.score >= SCORE_MIN_REPERES]   # pas de repère hors sujet
        if not formations and not passages:
            return ResultatSkill(statut="abstention", texte=(
                "Je n'ai trouvé aucune formation correspondante dans mes données. "
                "Tu peux élargir ta recherche sur Parcoursup ou Mon Master."))
        lignes = [f"- **{f.nom}** ({f.type}) à {f.ville}" + (" — alternance possible" if f.alternance else "") for f in formations]
        lignes.extend(p.texte for p in passages)
        sources = {f.source_url for f in formations}
        sources.update(p.url for p in passages if p.url)
        texte = "Voici des pistes et repères de formation :\n" + "\n".join(lignes)
        if formations:
            texte += "\n\nTu veux que je les enregistre dans ton suivi ?"
        return ResultatSkill(statut="reponse", texte=texte, sources=sorted(sources),
                             ids=[f.id for f in formations],
                             action=({"outil": "enregistrer_favoris", "args": {"session": ctx.session, "formation_ids": [f.id for f in formations]}} if formations else None))

    def _expliquer_diplomes(self, ctx: Contexte) -> ResultatSkill:
        """Une fiche officielle par diplôme cité (BUT, BTS, licence...), pour pouvoir les comparer."""
        ctx.trace.append({"type": "decision", "nom": "question_generale_diplomes", "diplomes": diplomes_cites(ctx.message)})
        retenus = []
        for diplome in diplomes_cites(ctx.message):
            candidats = ctx.appeler_outil("rechercher_aides", {"question": diplome, "domaine": "formations", "limite": 5})
            fiche = next((p for p in candidats if diplome in normaliser(p.titre)), None)   # la fiche DONT c'est le sujet
            if fiche:
                retenus.append(fiche)
        if not retenus:
            return ResultatSkill(statut="abstention", texte=(
                "Je n'ai pas de fiche fiable sur ces diplômes. Tu trouveras leur description sur onisep.fr."))
        texte = "Voici ce que disent les fiches officielles :\n\n" + "\n\n".join(f"**{p.titre}** : {p.texte}" for p in retenus)
        return ResultatSkill(statut="reponse", texte=texte, sources=sorted({p.url for p in retenus if p.url}))
