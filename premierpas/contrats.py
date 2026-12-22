"""Vocabulaire partagé par tout le projet.

Le routeur, les skills et l'évaluation importent ces noms d'ici. Une faute de
frappe devient ainsi une erreur visible, et non un comportement silencieux.
"""
from typing import Any, Literal, get_args

from pydantic import BaseModel

SkillName = Literal[
    "info_demarche",     # expliquer une démarche ou un droit, avec une source
    "verifier_aide",     # orienter vers une aide selon la situation
    "explorer_emploi",   # offres autour d'une ville et tendances du marché
    "analyser_cv",       # comparer un CV à une offre ou à un métier
    "plan_action",       # construire une suite d'étapes datées
]

SKILLS: tuple[SkillName, ...] = get_args(SkillName)


class Source(BaseModel):
    numero: int
    titre: str
    organisation: str
    url: str
    consulte_le: str


class Attente(BaseModel):
    """Question en cours : permet de comprendre une réponse courte comme « oui » ou « 1 500 € ».

    Gardée en mémoire le temps de l'échange, jamais enregistrée ni journalisée.
    """

    skill: SkillName = "verifier_aide"
    aide: str | None = None
    champ: str
    faits: dict[str, Any] = {}
    inconnus: list[str] = []
    relance: bool = False  # la question a déjà été reposée une fois


class ReponseSkill(BaseModel):
    """Ce que toute skill renvoie à l'agent."""

    statut: Literal["repondu", "abstention", "erreur", "question"]
    texte: str
    sources: list[Source] = []
    attente: Attente | None = None  # présent si statut = question
