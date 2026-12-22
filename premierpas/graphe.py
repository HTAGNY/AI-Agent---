"""Workflow explicite de l'agent, décrit une seule fois.

    reprise ─┬─> (réponse à une question) ──────────────┐
             └─> routage ─┬─> message_direct ───────────┤
                          ├─> demander_info ────────────┼─> conclusion
                          └─> une des skills ───────────┘

LangGraph exécute ce graphe s'il est installé ; sinon, une boucle Python suit
exactement la même table. Un test vérifie que les deux donnent le même résultat.
"""
from collections.abc import Callable
from typing import Any, TypedDict

from premierpas.contrats import Attente, ReponseSkill
from premierpas.profil import Profil
from premierpas.routeur import Decision, Destination
from premierpas.traces import Journal

try:
    from langgraph.graph import END, START, StateGraph
except ImportError:
    StateGraph = None

LANGGRAPH = StateGraph is not None
MAX_ETAPES = 10  # garde-fou : le chemin le plus long compte 4 nœuds
FIN = "fin"


class Etat(TypedDict, total=False):
    message: str
    profil: Profil
    attente: Attente | None
    journal: Journal
    decision: Decision
    destination: Destination
    reponse: ReponseSkill | None


Noeud = Callable[[Etat], dict[str, Any]]
Suite = str | tuple[Callable[[Etat], str], tuple[str, ...]]  # nœud fixe, ou choix parmi une liste fermée


def compiler(noeuds: dict[str, Noeud], suites: dict[str, Suite], depart: str,
             langgraph: bool = LANGGRAPH) -> Callable[[Etat], Etat]:
    return _avec_langgraph(noeuds, suites, depart) if langgraph else _sans_langgraph(noeuds, suites, depart)


def _avec_langgraph(noeuds: dict[str, Noeud], suites: dict[str, Suite], depart: str) -> Callable[[Etat], Etat]:
    graphe = StateGraph(Etat)
    for nom, noeud in noeuds.items():
        graphe.add_node(nom, noeud)
    graphe.add_edge(START, depart)
    for nom, suite in suites.items():
        if isinstance(suite, str):
            graphe.add_edge(nom, END if suite == FIN else suite)
        else:
            graphe.add_conditional_edges(nom, suite[0], {choix: choix for choix in suite[1]})
    application = graphe.compile()
    return lambda etat: application.invoke(etat, {"recursion_limit": MAX_ETAPES})


def _sans_langgraph(noeuds: dict[str, Noeud], suites: dict[str, Suite], depart: str) -> Callable[[Etat], Etat]:
    def lancer(etat: Etat) -> Etat:
        etat, nom = dict(etat), depart
        for _ in range(MAX_ETAPES):
            etat |= noeuds[nom](etat)
            suite = suites[nom]
            nom = suite if isinstance(suite, str) else suite[0](etat)
            if nom == FIN:
                return etat
        raise RuntimeError("Le workflow ne se termine pas.")
    return lancer
