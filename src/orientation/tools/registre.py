"""Registre d'outils : seul point d'entrée pour exécuter un outil."""
from dataclasses import dataclass
from typing import Any, Callable

from pydantic import BaseModel, TypeAdapter, ValidationError


class ToolError(Exception):
    pass


# Seules ces pannes sont « passagères » : réessayer peut réussir. Une erreur de logique
# (identifiant inconnu, ValueError...) redonnerait le même résultat, on ne la réessaie pas.
ERREURS_PASSAGERES = (TimeoutError, ConnectionError, OSError)

# Toute tentative compte dans le budget, y compris les appels refusés : une boucle d'appels
# invalides est arrêtée aussi vite qu'une boucle d'appels réussis.
TYPES_COMPTES = {"outil", "outil_refuse", "outil_entree_invalide", "outil_sortie_invalide"}


@dataclass
class Tool:
    nom: str
    entree: type[BaseModel]       # schéma Pydantic des arguments
    fonction: Callable
    approbation: bool = False
    sortie: Any = None            # type attendu du résultat (ex. list[Formation]), vérifié après exécution


class RegistreOutils:
    def __init__(self, max_appels: int = 6, max_essais: int = 2):
        self.outils: dict[str, Tool] = {}
        self.max_appels = max_appels      # limite d'exécution par message
        self.max_essais = max_essais      # nouvelles tentatives si l'outil a une panne passagère

    def enregistrer(self, outil: Tool) -> None:
        self.outils[outil.nom] = outil

    def appeler(self, nom: str, args: dict, autorises: list[str], trace: list,
                approuve: bool = False) -> object:
        # 0. budget : limite d'appels par message (tentatives refusées comprises)
        if sum(1 for e in trace if e["type"] in TYPES_COMPTES) >= self.max_appels:
            trace.append({"type": "budget_depasse", "nom": nom})
            raise ToolError("budget d'appels d'outils dépassé")
        # 1. permission : le skill a-t-il le droit d'utiliser cet outil ?
        if nom not in autorises or nom not in self.outils:
            trace.append({"type": "outil_refuse", "nom": nom})
            raise ToolError(f"outil non autorisé : {nom}")
        outil = self.outils[nom]
        # 1 bis. approbation humaine : verrou dans le code, pas seulement dans le prompt
        if outil.approbation and not approuve:
            trace.append({"type": "outil_refuse", "nom": nom, "raison": "accord requis"})
            raise ToolError(f"{nom} nécessite l'accord de l'étudiant")
        # 2. validation des arguments AVANT exécution
        try:
            entree = outil.entree(**args)
        except ValidationError as e:
            trace.append({"type": "outil_entree_invalide", "nom": nom, "erreur": str(e)[:200]})
            raise ToolError(f"arguments invalides pour {nom}") from e
        # 3. exécution : nouvelle tentative uniquement pour une panne passagère
        for essai in range(1, self.max_essais + 1):
            try:
                resultat = outil.fonction(entree)
            except ERREURS_PASSAGERES as e:
                trace.append({"type": "outil", "nom": nom, "essai": essai, "ok": False,
                              "passagere": True, "erreur": str(e)[:200]})
                continue
            except Exception as e:  # noqa: BLE001 - erreur définitive : inutile de réessayer
                trace.append({"type": "outil", "nom": nom, "essai": essai, "ok": False,
                              "passagere": False, "erreur": str(e)[:200]})
                raise ToolError(f"{nom} a échoué : {str(e)[:120]}") from e
            # 4. validation de la SORTIE : un outil ne renvoie que ce que son contrat annonce
            if outil.sortie is not None:
                try:
                    TypeAdapter(outil.sortie).validate_python(resultat)
                except ValidationError as e:
                    trace.append({"type": "outil_sortie_invalide", "nom": nom, "erreur": str(e)[:200]})
                    raise ToolError(f"sortie invalide pour {nom}") from e
            trace.append({"type": "outil", "nom": nom, "essai": essai, "ok": True,
                          "args": entree.model_dump()})
            return resultat
        raise ToolError(f"{nom} a échoué après {self.max_essais} essais")
