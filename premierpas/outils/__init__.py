"""Outils de l'agent. Tout nouvel outil doit être ajouté à `creer_registre`."""
from pathlib import Path

from premierpas.connaissances.recherche import Recherche
from premierpas.outils.aides import EVALUER_AIDE
from premierpas.outils.document import LIRE_DOCUMENT
from premierpas.outils.echeance import CALCULER_ECHEANCE
from premierpas.outils.emploi import creer_chercher_offres, creer_tendance_marche, creer_trouver_commune
from premierpas.outils.executeur import RegistreOutils
from premierpas.outils.export import DOSSIER_EXPORTS, creer_enregistrer_plan
from premierpas.outils.fiches import creer_chercher_fiches
from premierpas.web import Web


def creer_registre(recherche: Recherche, web: Web | None = None,
                   dossier_exports: Path = DOSSIER_EXPORTS) -> RegistreOutils:
    web = web or Web()
    return RegistreOutils([
        CALCULER_ECHEANCE, EVALUER_AIDE, LIRE_DOCUMENT, creer_chercher_fiches(recherche),
        creer_trouver_commune(web), creer_tendance_marche(web), creer_chercher_offres(web),
        creer_enregistrer_plan(dossier_exports),
    ])
