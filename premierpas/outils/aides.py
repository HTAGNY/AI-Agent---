"""Outil `evaluer_aide` : compare une situation aux conditions officielles."""
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from premierpas.aides.regles import REGLES, AideId
from premierpas.aides.situation import Situation
from premierpas.outils.executeur import Outil


class EntreeAide(BaseModel):
    model_config = ConfigDict(extra="forbid")

    aide: AideId
    situation: Situation
    inconnus: frozenset[str] = frozenset()  # questions restées sans réponse


class ConditionEvaluee(BaseModel):
    libelle: str
    etat: Literal["remplie", "non_remplie", "a_verifier"]


class SortieAide(BaseModel):
    verdict: Literal["non_eligible", "potentiellement_eligible", "a_completer"]
    conditions: list[ConditionEvaluee]
    champ_manquant: str | None = None


def evaluer_aide(entree: EntreeAide) -> dict[str, Any]:
    conditions, champ_manquant = [], None
    for condition in REGLES[entree.aide].conditions:
        resultat = condition.test(entree.situation)
        if isinstance(resultat, str):
            if resultat not in entree.inconnus:
                champ_manquant = champ_manquant or resultat
                continue
            resultat = None  # la personne ne sait pas : à vérifier avec l'organisme
        etat = {True: "remplie", False: "non_remplie", None: "a_verifier"}[resultat]
        conditions.append({"libelle": condition.libelle, "etat": etat})
    # Une seule condition non remplie suffit : inutile de poser les autres questions.
    if any(c["etat"] == "non_remplie" for c in conditions):
        return {"verdict": "non_eligible", "conditions": conditions}
    verdict = "a_completer" if champ_manquant else "potentiellement_eligible"
    return {"verdict": verdict, "conditions": conditions, "champ_manquant": champ_manquant}


EVALUER_AIDE = Outil(
    nom="evaluer_aide", entree=EntreeAide, sortie=SortieAide, fonction=evaluer_aide,
    skills=frozenset({"verifier_aide", "plan_action"}),
    champs_prives=frozenset({"situation"}),
)
