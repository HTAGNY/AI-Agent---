"""Accès aux API externes, avec un mode hors ligne.

PREMIERPAS_WEB choisit le mode :
- direct (défaut) : appelle les API ;
- enregistrer     : appelle les API et garde les réponses dont la licence le permet ;
- rejeu           : ne lit que les réponses enregistrées, sans réseau (démo, évaluation).
"""
import hashlib
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Literal

from premierpas.outils.executeur import ErreurTemporaire

DOSSIER = Path(__file__).parent / "enregistrements"
DELAI = 12  # secondes, par essai : geo.api.gouv.fr met parfois près de 10 s
Mode = Literal["direct", "enregistrer", "rejeu"]


class ErreurWeb(Exception):
    """Refus définitif (clé invalide, page absente) : réessayer ne sert à rien."""


def charger_env(fichier: Path = Path(__file__).parents[1] / ".env") -> None:
    """Lit `.env` (ignoré par Git) sans remplacer les variables déjà définies."""
    if fichier.exists():
        for ligne in fichier.read_text(encoding="utf-8").splitlines():
            cle, egal, valeur = ligne.partition("=")
            if egal and not cle.strip().startswith("#"):
                os.environ.setdefault(cle.strip(), valeur.strip().strip("\"'"))


class Web:
    def __init__(self, mode: Mode | None = None, dossier: Path = DOSSIER):
        self.mode = mode or os.getenv("PREMIERPAS_WEB", "direct")
        self._dossier = dossier
        self._cache: dict[str, Any] = {}

    def lire(self, service: str, url: str, params: dict[str, Any],
             secrets: dict[str, str] | None = None, enregistrable: bool = True) -> Any:
        """`secrets` part dans la requête, mais jamais dans un fichier ni dans une erreur."""
        cle = f"{service}_" + hashlib.sha256(json.dumps([url, params], sort_keys=True).encode()).hexdigest()[:12]
        if cle in self._cache:
            return self._cache[cle]
        fichier = self._dossier / f"{cle}.json"
        if self.mode == "rejeu":
            if not fichier.exists():
                raise ErreurWeb(f"{service} : pas de réponse enregistrée")
            reponse = json.loads(fichier.read_text(encoding="utf-8"))["reponse"]
        else:
            reponse = self._appeler(service, url, params | (secrets or {}))
            if self.mode == "enregistrer" and enregistrable:
                self._dossier.mkdir(exist_ok=True)
                fichier.write_text(json.dumps({"service": service, "params": params, "reponse": reponse},
                                              ensure_ascii=False, indent=1), encoding="utf-8")
        self._cache[cle] = reponse
        return reponse

    @staticmethod
    def _appeler(service: str, url: str, params: dict[str, Any]) -> Any:
        requete = urllib.request.Request(f"{url}?{urllib.parse.urlencode(params)}",
                                         headers={"Accept": "application/json", "User-Agent": "assistant-emploi/0.1"})
        try:
            with urllib.request.urlopen(requete, timeout=DELAI) as reponse:
                return json.loads(reponse.read())
        except urllib.error.HTTPError as erreur:
            # `from None` : l'erreur d'origine contient l'URL, donc la clé.
            if erreur.code == 429 or erreur.code >= 500:
                raise ErreurTemporaire(f"{service} : HTTP {erreur.code}") from None
            raise ErreurWeb(f"{service} : HTTP {erreur.code}") from None
        except (OSError, ValueError):  # réseau, délai dépassé, réponse illisible
            raise ErreurTemporaire(f"{service} : sans réponse") from None
