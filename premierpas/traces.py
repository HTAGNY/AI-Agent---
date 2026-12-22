"""Journal d'exécution : une ligne JSON par événement, un identifiant par demande."""
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from premierpas.guardrails import masquer

FICHIER_DEFAUT = Path(__file__).parents[1] / "traces" / "premierpas.jsonl"


def _nettoyer(valeur: Any) -> Any:
    """Masque les données sensibles, y compris dans les listes et dictionnaires."""
    if isinstance(valeur, str):
        return masquer(valeur)
    if isinstance(valeur, dict):
        return {cle: _nettoyer(v) for cle, v in valeur.items()}
    if isinstance(valeur, (list, tuple)):
        return [_nettoyer(v) for v in valeur]
    return valeur


class Journal:
    """Créer un journal par demande : tous ses événements partagent `trace_id`."""

    def __init__(self, fichier: Path = FICHIER_DEFAUT):
        self.fichier = fichier
        self.trace_id = uuid.uuid4().hex[:12]
        self._etape = 0

    def evenements(self) -> list[dict[str, Any]]:
        """Événements de cette demande, relus dans le fichier : ce qui est montré est ce qui est enregistré."""
        if not self.fichier.exists():
            return []
        with self.fichier.open(encoding="utf-8") as f:
            return [json.loads(ligne) for ligne in f if self.trace_id in ligne]

    def noter(self, evenement: str, **details: Any) -> None:
        self._etape += 1
        ligne = {
            "trace_id": self.trace_id,
            "etape": self._etape,
            "heure": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "evenement": evenement,
            "details": _nettoyer(details),
        }
        self.fichier.parent.mkdir(parents=True, exist_ok=True)
        with self.fichier.open("a", encoding="utf-8") as f:
            f.write(json.dumps(ligne, ensure_ascii=False, default=str) + "\n")
