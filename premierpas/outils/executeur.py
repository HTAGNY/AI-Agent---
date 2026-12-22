"""Exécution contrôlée des outils.

Une skill n'appelle jamais une fonction directement : elle passe par
`Executeur.executer`, qui applique les contrôles dans cet ordre :
budget, existence, permission, entrée, approbation, exécution, sortie.

L'idée du registre et des entrées Pydantic vient de `tools.py` (Choixpeau).
"""
import hashlib
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, ValidationError

from premierpas.contrats import SkillName
from premierpas.traces import Journal

MAX_APPELS = 5   # par demande de l'utilisateur
MAX_ESSAIS = 2   # par appel, uniquement pour une erreur temporaire


class ErreurTemporaire(Exception):
    """À lever par un outil quand un nouvel essai peut réussir (réseau, délai)."""


@dataclass(frozen=True)
class Outil:
    nom: str
    entree: type[BaseModel]
    sortie: type[BaseModel]
    fonction: Callable[[Any], dict[str, Any]]
    skills: frozenset[SkillName]                 # qui a le droit de l'utiliser
    approbation: bool = False                    # l'utilisateur doit-il confirmer ?
    champs_prives: frozenset[str] = field(default_factory=frozenset)  # absents des traces


Statut = Literal[
    "ok", "budget_epuise", "outil_inconnu", "non_autorise",
    "entree_invalide", "approbation_requise", "echec", "sortie_invalide",
]


class ResultatOutil(BaseModel):
    """Un outil ne fait jamais planter l'agent : il renvoie toujours ceci."""

    outil: str
    statut: Statut
    donnees: dict[str, Any] = {}
    erreur: str | None = None
    essais: int = 0
    demande_id: str | None = None  # à faire approuver, si statut = approbation_requise

    @property
    def ok(self) -> bool:
        return self.statut == "ok"


class RegistreOutils:
    """Liste fermée : un outil absent d'ici ne peut pas être exécuté."""

    def __init__(self, outils: Iterable[Outil] = ()):
        self._outils: dict[str, Outil] = {}
        for outil in outils:
            if outil.nom in self._outils:
                raise ValueError(f"Outil déjà enregistré : {outil.nom}")
            self._outils[outil.nom] = outil

    def get(self, nom: str) -> Outil | None:
        return self._outils.get(nom)


def _resumer(erreur: ValidationError) -> str:
    """Champs en cause, sans recopier les valeurs (elles peuvent être privées)."""
    return " ; ".join(
        f"{'.'.join(map(str, e['loc'])) or 'ensemble'} : {e['msg']}" for e in erreur.errors()
    )


class Executeur:
    """Créer un exécuteur par demande : le budget repart ainsi de zéro."""

    def __init__(self, registre: RegistreOutils, skill: SkillName, journal: Journal,
                 approbations: Iterable[str] = (), max_appels: int = MAX_APPELS):
        self._registre = registre
        self._skill = skill
        self._journal = journal
        self._approbations = set(approbations)
        self._max_appels = max_appels
        self.appels = 0

    def executer(self, nom: str, donnees: dict[str, Any]) -> ResultatOutil:
        debut = time.perf_counter()
        resultat = self._controler_et_lancer(nom, donnees)
        outil = self._registre.get(nom)
        prives = outil.champs_prives if outil else frozenset()
        self._journal.noter(
            "outil",
            skill=self._skill, outil=nom, statut=resultat.statut, essais=resultat.essais,
            entree={c: "[privé]" if c in prives else v for c, v in donnees.items()},
            erreur=resultat.erreur, appel=self.appels,
            duree_ms=round((time.perf_counter() - debut) * 1000, 1),
        )
        return resultat

    def _controler_et_lancer(self, nom: str, donnees: dict[str, Any]) -> ResultatOutil:
        def refus(statut: Statut, erreur: str, **extra: Any) -> ResultatOutil:
            return ResultatOutil(outil=nom, statut=statut, erreur=erreur, **extra)

        if self.appels >= self._max_appels:
            return refus("budget_epuise", f"Limite de {self._max_appels} appels atteinte.")
        self.appels += 1  # un appel refusé compte aussi : cela arrête une boucle d'erreurs

        outil = self._registre.get(nom)
        if outil is None:
            return refus("outil_inconnu", "Cet outil n'existe pas.")
        if self._skill not in outil.skills:
            return refus("non_autorise", f"La skill {self._skill} n'a pas accès à cet outil.")
        try:
            entree = outil.entree.model_validate(donnees)
        except ValidationError as erreur:
            return refus("entree_invalide", _resumer(erreur))

        if outil.approbation:
            demande_id = self._empreinte(nom, entree)
            if demande_id not in self._approbations:
                return refus("approbation_requise", "L'utilisateur doit confirmer.", demande_id=demande_id)
            self._approbations.remove(demande_id)  # une confirmation = une exécution

        return self._lancer(outil, entree)

    @staticmethod
    def _empreinte(nom: str, entree: BaseModel) -> str:
        """Lie l'accord à cet outil ET à ces données : les modifier l'annule."""
        return hashlib.sha256(f"{nom}:{entree.model_dump_json()}".encode()).hexdigest()[:16]

    @staticmethod
    def _lancer(outil: Outil, entree: BaseModel) -> ResultatOutil:
        # Une action soumise à approbation n'est jamais relancée automatiquement :
        # si elle a réussi avant l'erreur, elle serait faite deux fois.
        max_essais = 1 if outil.approbation else MAX_ESSAIS
        for essai in range(1, max_essais + 1):
            try:
                brut = outil.fonction(entree)
            except ErreurTemporaire:
                if essai < max_essais:
                    continue
                return ResultatOutil(outil=outil.nom, statut="echec", essais=essai,
                                     erreur="Service momentanément indisponible.")
            except Exception as erreur:  # noqa: BLE001 - un outil ne doit pas arrêter l'agent
                return ResultatOutil(outil=outil.nom, statut="echec", essais=essai,
                                     erreur=f"Erreur interne ({type(erreur).__name__}).")
            try:
                sortie = outil.sortie.model_validate(brut)
            except ValidationError as erreur:
                return ResultatOutil(outil=outil.nom, statut="sortie_invalide", essais=essai,
                                     erreur=_resumer(erreur))
            return ResultatOutil(outil=outil.nom, statut="ok", essais=essai,
                                 donnees=sortie.model_dump())
        raise AssertionError("inaccessible : max_essais vaut au moins 1")
