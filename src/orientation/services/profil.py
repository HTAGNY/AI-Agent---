"""Persistance du profil par session (fichier JSON local, ignoré par Git)."""
import json
from pathlib import Path

from orientation.schemas import ProfilEtudiant

DOSSIER = Path(__file__).resolve().parents[3] / "sessions"


def charger(session: str) -> ProfilEtudiant:
    f = DOSSIER / f"{session}.json"
    return ProfilEtudiant(**json.loads(f.read_text(encoding="utf-8"))) if f.exists() else ProfilEtudiant()


def sauvegarder(session: str, profil: ProfilEtudiant) -> None:
    DOSSIER.mkdir(exist_ok=True)
    (DOSSIER / f"{session}.json").write_text(profil.model_dump_json(indent=1), encoding="utf-8")

def charger_attente(session: str) -> dict | None:
    f = DOSSIER / f"{session}_attente.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def sauvegarder_attente(session: str, attente: dict | None) -> None:
    DOSSIER.mkdir(exist_ok=True)
    f = DOSSIER / f"{session}_attente.json"
    if attente is None:
        f.unlink(missing_ok=True)
    else:
        f.write_text(json.dumps(attente, ensure_ascii=False), encoding="utf-8")

def charger_memoire(session: str) -> dict:
    """Mémoire de la conversation : dernières formations proposées, action en attente."""
    f = DOSSIER / f"{session}_memoire.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    return {"derniers_resultats": [], "action_en_attente": None}


def sauvegarder_memoire(session: str, memoire: dict) -> None:
    DOSSIER.mkdir(exist_ok=True)
    (DOSSIER / f"{session}_memoire.json").write_text(json.dumps(memoire, ensure_ascii=False), encoding="utf-8")


def ajouter_favoris(session: str, formation_ids: list[str]) -> int:
    """Ajoute des formations aux favoris de l'étudiant ; renvoie le nombre total de favoris."""
    DOSSIER.mkdir(exist_ok=True)
    f = DOSSIER / f"{session}_favoris.json"
    favoris = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    favoris = list(dict.fromkeys(favoris + formation_ids))
    f.write_text(json.dumps(favoris, ensure_ascii=False), encoding="utf-8")
    return len(favoris)