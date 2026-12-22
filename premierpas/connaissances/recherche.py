"""Recherche hybride dans les fiches : mots communs (BM25) + sens (embeddings).

Chaque section d'une fiche est un passage. Elle traite d'un seul sujet : inutile
de découper à une longueur fixe, ce qui couperait des conditions en deux.
"""
import hashlib
import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

from premierpas.guardrails import normaliser

DOSSIER_FICHES = Path(__file__).parent / "fiches"
FICHIER_INDEX = Path(__file__).parent / "index.json"  # calculé, non versionné

Methode = Literal["bm25", "dense", "hybride"]

_MOTS_VIDES = set(
    "a ai as au aux avec avoir c ce cela ces cette ceux comment d dans de des dois doit donc du elle en "
    "est et etre faire fait faut il ils j je l la le les leur lui m ma mais me mes moi mon n ne nous on "
    "ou par pas peut peux plus pour puis qu quand que quel quelle quelles quels qui quoi s sa sans se ses "
    "si son sont sous sur t ta te tes toi ton tu un une vos votre vous y ete soit cas combien existe".split()
)


def mots(texte: str) -> list[str]:
    """Mots utiles, réduits à 6 lettres : « apprenti » et « apprentissage » se rejoignent."""
    return [m[:6] for m in re.findall(r"[a-z0-9]+", normaliser(texte)) if m not in _MOTS_VIDES]


class Vectoriseur(Protocol):
    modele_vecteurs: str

    def vectoriser(self, textes: list[str]) -> list[list[float]]: ...


@dataclass(frozen=True)
class Passage:
    fiche: str
    titre: str
    section: str
    organisation: str
    url: str
    consulte_le: str
    texte: str

    @property
    def contenu(self) -> str:
        """Le titre fait partie du texte cherché : il donne le sujet du passage."""
        return f"{self.titre} — {self.section}. {self.texte}"


@dataclass(frozen=True)
class Trouvaille:
    passage: Passage
    similarite: float  # cosinus, sert à décider d'une abstention


def charger_passages(dossier: Path = DOSSIER_FICHES) -> list[Passage]:
    passages = []
    for chemin in sorted(dossier.glob("*.json")):
        f = json.loads(chemin.read_text(encoding="utf-8"))
        passages += [
            Passage(f["id"], f["titre"], s["titre"], f["organisation"], f["url"], f["consulte_le"], s["texte"])
            for s in f["sections"]
        ]
    return passages


def _cosinus(a: list[float], b: list[float]) -> float:
    normes = math.hypot(*a) * math.hypot(*b)
    return sum(x * y for x, y in zip(a, b, strict=True)) / normes if normes else 0.0


class Recherche:
    def __init__(self, vectoriseur: Vectoriseur, passages: list[Passage] | None = None,
                 fichier_index: Path | None = FICHIER_INDEX):
        self.passages = charger_passages() if passages is None else passages
        self._vectoriseur = vectoriseur
        self._fichier_index = fichier_index
        self._vecteurs: list[list[float]] | None = None
        self._sacs = [Counter(mots(p.contenu)) for p in self.passages]
        self._longueur_moyenne = sum(s.total() for s in self._sacs) / max(1, len(self._sacs))
        self._presence = Counter(m for sac in self._sacs for m in sac)

    def chercher(self, question: str, nombre: int = 4, methode: Methode = "hybride") -> list[Trouvaille]:
        similarites = self._similarites(question)
        dense = sorted(range(len(self.passages)), key=lambda i: -similarites[i])
        scores = self._bm25(question)
        lexical = sorted((i for i, s in enumerate(scores) if s > 0), key=lambda i: -scores[i])
        classements = {"bm25": [lexical], "dense": [dense], "hybride": [lexical, dense]}[methode]
        # Fusion par rang (RRF) : BM25 et cosinus n'ont pas la même échelle, leurs
        # rangs si. Un passage bien placé dans les deux listes passe devant.
        fusion: Counter[int] = Counter()
        for classement in classements:
            for rang, i in enumerate(classement, 1):
                fusion[i] += 1 / (60 + rang)
        return [Trouvaille(self.passages[i], similarites[i]) for i, _ in fusion.most_common(nombre)]

    def _bm25(self, question: str, k1: float = 1.5, b: float = 0.75) -> list[float]:
        n, scores = len(self._sacs), []
        for sac in self._sacs:
            score = 0.0
            for mot in set(mots(question)):
                if frequence := sac[mot]:
                    rarete = math.log(1 + (n - self._presence[mot] + 0.5) / (self._presence[mot] + 0.5))
                    longueur = 1 - b + b * sac.total() / self._longueur_moyenne
                    score += rarete * frequence * (k1 + 1) / (frequence + k1 * longueur)
            scores.append(score)
        return scores

    def _similarites(self, question: str) -> list[float]:
        if self._vecteurs is None:
            self._vecteurs = self._charger_vecteurs()
        # nomic-embed-text attend ces préfixes précis.
        vecteur = self._vectoriseur.vectoriser([f"search_query: {question}"])[0]
        return [_cosinus(vecteur, v) for v in self._vecteurs]

    def _charger_vecteurs(self) -> list[list[float]]:
        """Recalcule l'index seulement si une fiche ou le modèle a changé."""
        textes = [f"search_document: {p.contenu}" for p in self.passages]
        empreinte = hashlib.sha256("\n".join([self._vectoriseur.modele_vecteurs, *textes]).encode()).hexdigest()
        if self._fichier_index and self._fichier_index.exists():
            index = json.loads(self._fichier_index.read_text(encoding="utf-8"))
            if index["empreinte"] == empreinte:
                return index["vecteurs"]
        vecteurs = self._vectoriseur.vectoriser(textes)
        if self._fichier_index:
            self._fichier_index.write_text(json.dumps({"empreinte": empreinte, "vecteurs": vecteurs}), encoding="utf-8")
        return vecteurs
