"""État persistant : retrouver sa conversation après avoir fermé l'application.

- Facultatif : rien n'est écrit tant que la personne ne l'a pas demandé.
- Trié : les échanges sur les aides et le CV ne vont jamais sur le disque.
- Daté : un état plus ancien que `DUREE` est supprimé.
- Robuste : écriture en deux temps, et tout est revalidé à la lecture.

Le fichier est dans le dossier personnel, hors du projet : il n'entre donc ni
dans Git, ni dans la copie en ligne si le projet est dans un dossier OneDrive.
"""
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from premierpas.contrats import Attente, SkillName, Source
from premierpas.guardrails import masquer
from premierpas.profil import Profil

DUREE = timedelta(days=90)
SKILLS_PRIVEES: frozenset[SkillName] = frozenset({"verifier_aide", "analyser_cv"})  # revenus, logement, CV
NON_GARDE = "(Échange sur ta situation ou ton CV : non enregistré. Pour y revenir, repose ta question.)"


class Echange(BaseModel):
    role: Literal["user", "assistant"]
    texte: str
    sources: list[Source] = []
    skill: str = ""                                            # libellé affiché
    prive: bool = False                                        # vrai : le texte ne va pas sur le disque
    trace: list[dict[str, Any]] = Field(default=[], exclude=True)  # déjà dans le journal


class Etat(BaseModel):
    """Tout ce qu'il faut pour reprendre là où on s'était arrêté."""

    model_config = ConfigDict(extra="forbid")

    version: Literal[1] = 1
    enregistre_le: datetime = Field(default_factory=datetime.now)
    profil: Profil = Profil()
    echanges: list[Echange] = []
    attente: Attente | None = None   # question en cours
    plan_donne: bool = False
    etapes_faites: list[str] = []    # identifiants du catalogue `etapes.py`


def trier(etat: Etat) -> Etat:
    """Version qui peut aller sur le disque. Une suite d'échanges privés devient une seule ligne."""
    echanges: list[Echange] = []
    for e in etat.echanges:
        if not e.prive:
            echanges.append(e.model_copy(update={"texte": masquer(e.texte)}))
        elif not echanges or echanges[-1].texte != NON_GARDE:
            echanges.append(Echange(role="assistant", texte=NON_GARDE))
    attente = None if etat.attente and etat.attente.skill in SKILLS_PRIVEES else etat.attente
    return etat.model_copy(update={"echanges": echanges, "attente": attente, "enregistre_le": datetime.now()})


class Memoire:
    """L'existence du fichier vaut accord : pas de fichier, pas de mémoire."""

    def __init__(self, fichier: Path | None = None):
        dossier = Path(os.getenv("PREMIERPAS_MEMOIRE") or Path.home() / ".premierpas")
        self.fichier = fichier or dossier / "etat.json"

    @property
    def active(self) -> bool:
        return self.fichier.exists()

    def enregistrer(self, etat: Etat) -> None:
        self.fichier.parent.mkdir(parents=True, exist_ok=True)
        # Écrire à côté puis remplacer d'un coup : une coupure ne laisse jamais un fichier à moitié écrit.
        provisoire = self.fichier.with_suffix(".tmp")
        provisoire.write_text(trier(etat).model_dump_json(indent=1), encoding="utf-8")
        os.replace(provisoire, self.fichier)

    def charger(self) -> tuple[Etat | None, str | None]:
        """L'état, ou None et la raison à afficher (None si rien n'était enregistré)."""
        if not self.active:
            return None, None
        try:
            etat = Etat.model_validate_json(self.fichier.read_text(encoding="utf-8"))
        except OSError:
            return None, "Je n'arrive pas à lire ta conversation enregistrée pour le moment."
        except (ValidationError, UnicodeDecodeError):
            # Mis de côté et non supprimé : la personne peut encore vouloir le contenu.
            os.replace(self.fichier, self.fichier.with_suffix(".illisible"))
            return None, "Ta conversation enregistrée est abîmée : je repars de zéro."
        if datetime.now() - etat.enregistre_le.replace(tzinfo=None) > DUREE:
            self.effacer()
            return None, f"Ta conversation avait plus de {DUREE.days} jours : je l'ai supprimée."
        return etat, None

    def effacer(self) -> None:
        for suffixe in (".json", ".tmp", ".illisible"):
            self.fichier.with_suffix(suffixe).unlink(missing_ok=True)
