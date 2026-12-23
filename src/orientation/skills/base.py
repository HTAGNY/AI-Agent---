from dataclasses import dataclass
from typing import Callable, Optional
from dataclasses import dataclass, field
from orientation.schemas import ProfilEtudiant, ResultatSkill


@dataclass
class Contexte:
    message: str
    profil: ProfilEtudiant
    appeler_outil: Callable      # appeler_outil(nom, args) -> passe par le registre
    trace: list

    session: str = ""
    derniers_resultats: list[str] = field(default_factory=list)
    historique: list[dict] = field(default_factory=list)
    memoire_durable: dict = field(default_factory=dict)
    preferences: dict = field(default_factory=dict)


class Skill:
    nom: str = ""
    outils_autorises: list[str] = []

    def precondition(self, ctx: Contexte) -> Optional[str]:
        """Renvoie une question si une info indispensable manque, sinon None."""
        return None

    def executer(self, ctx: Contexte) -> ResultatSkill:
        raise NotImplementedError