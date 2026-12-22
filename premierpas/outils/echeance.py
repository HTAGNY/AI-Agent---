"""Outil `calculer_echeance` : combien de mois avant (ou depuis) une date ?

Un LLM se trompe facilement en calculant des dates ; Python, non.
"""
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from premierpas.outils.executeur import Outil
from premierpas.profil import Mois


class EntreeEcheance(BaseModel):
    model_config = ConfigDict(extra="forbid")

    date_cible: Mois
    aujourd_hui: Mois  # fourni par l'appelant : le résultat reste reproductible


class SortieEcheance(BaseModel):
    mois_restants: int  # négatif si la date est passée
    situation: Literal["passee", "ce_mois", "a_venir"]


def _en_mois(date: str) -> int:
    annee, mois = date.split("-")
    return int(annee) * 12 + int(mois)


def ajouter_mois(date: str, nombre: int) -> str:
    annee, mois = divmod(_en_mois(date) - 1 + nombre, 12)
    return f"{annee}-{mois + 1:02}"


def calculer_echeance(entree: EntreeEcheance) -> dict[str, Any]:
    ecart = _en_mois(entree.date_cible) - _en_mois(entree.aujourd_hui)
    situation = "ce_mois" if ecart == 0 else "a_venir" if ecart > 0 else "passee"
    return {"mois_restants": ecart, "situation": situation}


CALCULER_ECHEANCE = Outil(
    nom="calculer_echeance",
    entree=EntreeEcheance,
    sortie=SortieEcheance,
    fonction=calculer_echeance,
    skills=frozenset({"plan_action"}),
)
