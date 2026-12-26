"""Skill aides : répondre UNIQUEMENT à partir des fiches officielles (RAG), ou s'abstenir.

Trois protections :
1. abstention si la question porte sur des mots absents de toutes les fiches (IA05) ;
2. abstention si aucune fiche pertinente n'est trouvée ;
3. avertissement si une fiche utilisée est ancienne, et consigne de signaler les contradictions (IA07).
"""
import re
from datetime import date

from orientation.knowledge.catalogue import mots, mots_inconnus, normaliser
from orientation.guardrails.regles import filtrer_phrases_non_ancrees
from orientation.llm.client import rediger_depuis_sources
from orientation.schemas import ResultatSkill
from orientation.skills.base import Contexte, Skill

FRAICHEUR_MAX_JOURS = 365   # au-delà, une fiche est considérée comme potentiellement obsolète
SCORE_MIN = 0.3             # même seuil que les repères du skill formations
PART_DU_MEILLEUR = 0.8      # un extrait nettement moins pertinent que le meilleur n'est pas transmis au LLM
ABSTENTION = ("Je n'ai pas trouvé d'information fiable sur ce point dans mes fiches officielles. "
              "Je préfère ne pas inventer : consulte service-public.fr ou le Crous de ton académie.")


# Mots qui décrivent la SITUATION de l'étudiant (niveau, statut), pas le SUJET de la question :
# ils ne doivent pas déclencher l'abstention même s'ils n'apparaissent dans aucune fiche.
MOTS_DE_CONTEXTE = {"terminale", "premiere", "seconde", "lycee", "lyceen", "lyceenne", "licence", "master",
                    "bts", "but", "bac", "annee", "etudiant", "etudiante", "alternant", "alternante", "apprenti"}


def mots_du_sujet_inconnus(message: str) -> set[str]:
    """Mots inconnus des fiches, sans compter le contexte de l'étudiant.

    Seuls les noms propres précédés de « à » sont ignorés : « à Lille » décrit où vit l'étudiant,
    alors que « en Thaïlande » peut être le SUJET même de la question (correction après le test T08).
    """
    villes = {normaliser(m) for m in re.findall(r"\b[àa]\s+([A-ZÉÈÀ][a-zéèêàçîïôû-]+)", message)}
    return {m for m in mots_inconnus(message) if m not in MOTS_DE_CONTEXTE and m not in villes}


def fiches_anciennes(passages: list, aujourd_hui: date | None = None) -> list[str]:
    """Titres des fiches vérifiées il y a plus de FRAICHEUR_MAX_JOURS jours (ou jamais datées)."""
    aujourd_hui = aujourd_hui or date.today()
    anciennes = []
    for p in passages:
        try:
            age = (aujourd_hui - date.fromisoformat(p.verifie_le)).days
        except ValueError:          # date absente ou mal écrite : on ne peut pas garantir la fraîcheur
            age = FRAICHEUR_MAX_JOURS + 1
        if age > FRAICHEUR_MAX_JOURS and p.titre not in anciennes:
            anciennes.append(p.titre)
    return anciennes


class SkillAides(Skill):
    nom = "aides"
    outils_autorises = ["rechercher_aides"]

    def executer(self, ctx: Contexte) -> ResultatSkill:
        # Protection 1 : les mots clés de la question n'existent dans aucune fiche
        inconnus = mots_du_sujet_inconnus(ctx.message)
        if len(inconnus) >= 2 and len(inconnus) / max(len(mots(ctx.message)), 1) >= 0.4:
            ctx.trace.append({"type": "decision", "nom": "abstention_mots_inconnus", "mots": sorted(inconnus)})
            return ResultatSkill(statut="abstention", texte=(
                f"Je n'ai pas d'information fiable sur ce sujet ({', '.join(sorted(inconnus))}) dans mes fiches officielles. "
                "Je préfère ne pas inventer : consulte service-public.fr ou le Crous de ton académie."))

        # Protection 2 : aucune fiche pertinente
        passages = ctx.appeler_outil("rechercher_aides", {"question": ctx.message, "domaine": "aides"})
        if passages:
            seuil = max(SCORE_MIN, PART_DU_MEILLEUR * passages[0].score)
            ecartes = [p.titre for p in passages if p.score < seuil]
            passages = [p for p in passages if p.score >= seuil]
            if ecartes:
                ctx.trace.append({"type": "decision", "nom": "extraits_faibles_ecartes", "fiches": ecartes})
        if not passages:
            return ResultatSkill(statut="abstention", texte=ABSTENTION)

        # La date de vérification accompagne chaque extrait : le LLM peut repérer
        # une contradiction et privilégier l'information la plus récente.
        extraits = ("Si deux extraits se contredisent, signale-le et privilégie le plus récent.\n\n"
                    + "\n\n".join(f"[{p.titre} — vérifié le {p.verifie_le}] {p.texte}" for p in passages))
        texte = rediger_depuis_sources(ctx.message, extraits, ctx.trace)
        if texte is None:
            return ResultatSkill(statut="erreur", texte=(
                "J'ai retrouvé des documents pertinents, mais le service de rédaction est indisponible. "
                "Je préfère ne pas reformuler ces informations sans contrôle. Réessaie dans un instant."))

        # Contrôle d'ancrage : un montant, un délai ou une date doit venir des fiches (ou de la question)
        texte, retirees = filtrer_phrases_non_ancrees(texte, ctx.message + "\n" + extraits)
        if retirees:
            ctx.trace.append({"type": "garde_fou_sortie", "probleme": "chiffre_non_source",
                              "phrases_retirees": len(retirees)})
        if not texte:
            return ResultatSkill(statut="abstention", texte=ABSTENTION)

        # Protection 3 : avertir si une fiche utilisée est ancienne
        if anciennes := fiches_anciennes(passages):
            ctx.trace.append({"type": "decision", "nom": "fiche_ancienne", "fiches": anciennes})
            texte += ("\n\n⚠️ Certaines informations viennent de fiches vérifiées il y a plus d'un an "
                      f"({', '.join(anciennes)}) : les conditions ou montants ont pu changer, vérifie sur le site officiel.")

        sources = sorted({f"{p.titre} — {p.organisme} (vérifié le {p.verifie_le}) {p.url}" for p in passages})
        return ResultatSkill(statut="reponse", texte=texte, sources=sources)
