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


def rediger_et_controler(question: str, extraits: str, trace: list) -> str | None:
    """Rédaction RAG suivie d'un contrôle d'ancrage : toute phrase contenant un nombre absent
    de la question et des extraits est retirée. Renvoie None si le LLM est indisponible
    ou si plus rien de vérifiable ne reste (le skill applique alors son repli)."""
    from orientation.guardrails.regles import filtrer_phrases_non_ancrees
    from orientation.llm.client import rediger_depuis_sources

    texte = rediger_depuis_sources(question, extraits, trace)
    if not texte:
        return None
    filtre, retirees = filtrer_phrases_non_ancrees(texte, question + "\n" + extraits)
    if retirees:
        trace.append({"type": "garde_fou_sortie", "probleme": "chiffre_non_source",
                      "phrases_retirees": len(retirees)})
    return filtre or None


class Skill:
    nom: str = ""
    outils_autorises: list[str] = []

    def precondition(self, ctx: Contexte) -> Optional[str]:
        """Renvoie une question si une info indispensable manque, sinon None."""
        return None

    def executer(self, ctx: Contexte) -> ResultatSkill:
        raise NotImplementedError