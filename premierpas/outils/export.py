"""Outil `enregistrer_plan` : seul outil qui écrit sur l'ordinateur, donc soumis à accord."""
from datetime import datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from premierpas.outils.executeur import Outil

DOSSIER_EXPORTS = Path(__file__).parents[2] / "exports"  # ignoré par Git


class EntreePlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contenu: str = Field(min_length=1, max_length=20_000)


class SortiePlan(BaseModel):
    fichier: str


def creer_enregistrer_plan(dossier: Path = DOSSIER_EXPORTS) -> Outil:
    def enregistrer(entree: EntreePlan) -> dict[str, Any]:
        dossier.mkdir(parents=True, exist_ok=True)
        # Nom choisi par le code ; mode « x » : refuse d'écraser un fichier existant.
        fichier = dossier / f"plan_{datetime.now():%Y-%m-%d_%Hh%M_%S%f}.md"
        with fichier.open("x", encoding="utf-8") as f:
            f.write("# Mon plan d'action\n\n" + entree.contenu)
        return {"fichier": str(fichier)}

    return Outil("enregistrer_plan", EntreePlan, SortiePlan, enregistrer, frozenset({"plan_action"}),
                 approbation=True, champs_prives=frozenset({"contenu"}))
