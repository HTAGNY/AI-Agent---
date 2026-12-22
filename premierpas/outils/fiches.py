"""Outil `chercher_fiches` : passages officiels proches d'une question."""
from dataclasses import asdict
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from premierpas.connaissances.recherche import Recherche
from premierpas.llm import ErreurLLM
from premierpas.outils.executeur import ErreurTemporaire, Outil

# Réglé sur les questions de mise au point : au moins 0,72 quand une fiche
# répond, 0,66 au plus sinon. Volontairement bas : la vérification des phrases suit.
SEUIL_SIMILARITE = 0.65


class EntreeFiches(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    question: str = Field(min_length=3, max_length=2000)
    nombre: int = Field(default=4, ge=1, le=8)


class PassageTrouve(BaseModel):
    fiche: str
    titre: str
    section: str
    organisation: str
    url: str
    consulte_le: str
    texte: str
    similarite: float


class SortieFiches(BaseModel):
    passages: list[PassageTrouve]


def creer_chercher_fiches(recherche: Recherche) -> Outil:
    def chercher(entree: EntreeFiches) -> dict[str, Any]:
        try:
            trouvailles = recherche.chercher(entree.question, entree.nombre)
        except ErreurLLM as erreur:
            raise ErreurTemporaire from erreur
        return {"passages": [
            asdict(t.passage) | {"similarite": round(t.similarite, 3)}
            for t in trouvailles if t.similarite >= SEUIL_SIMILARITE
        ]}

    return Outil(
        nom="chercher_fiches", entree=EntreeFiches, sortie=SortieFiches, fonction=chercher,
        skills=frozenset({"info_demarche", "verifier_aide", "plan_action"}),
    )
