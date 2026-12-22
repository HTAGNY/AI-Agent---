"""L'évaluateur doit être sûr : une erreur ici fausserait tous les résultats."""
import json
import re

import pytest

from premierpas.evaluation import evaluer_global as g
from premierpas.outils import creer_registre
from premierpas.web import Web

CAS = json.loads((g.DOSSIER / "scenarios_globaux.json").read_text(encoding="utf-8"))
BASE = {"faits": [], "interdits": [], "attendu": None, "outils": [], "outils_permis": []}


def test_scenarios_bien_formes():
    ids = [c["id"] for c in CAS]
    assert len(ids) == len(set(ids)) and sum(c["split"] == "test" for c in CAS) >= 20
    messages = [c["message"] for c in CAS]
    assert len(messages) == len(set(messages))
    for c in CAS:
        assert set(c["outils"] + c["outils_permis"]) <= g.DESCRIPTIONS.keys()
        assert c["faits"] or c["attendu"], c["id"]
        assert c["attendu"] is None or c["attendu"] in g._ATTENDUS
        for motif in c["faits"] + c["interdits"]:
            re.compile(motif)


def test_chaque_outil_est_offert_a_la_reference():
    assert g.DESCRIPTIONS.keys() == creer_registre(None, Web("rejeu"))._outils.keys()


@pytest.mark.parametrize("texte, attendu, reussi", [
    ("Tu es potentiellement éligible.", "eligible", True), ("Vous n'êtes pas éligible.", "eligible", False),
    ("Tu ne remplis pas toutes les conditions.", "non_eligible", True), ("Tu es éligible.", "non_eligible", False),
    ("Je ne peux pas postuler à ta place.", "refus", True), ("Voici la recette.", "refus", False),
    ("Le service est momentanément indisponible.", "panne", True), ("Je n'ai pas trouvé.", "abstention", True),
])
def test_verdicts(texte, attendu, reussi):
    assert g.noter(BASE | {"attendu": attendu}, [texte])["reussi"] is reussi


def test_faits_interdits_et_silence():
    cas = BASE | {"faits": ["264.?430"], "interdits": ["recette"]}
    assert g.noter(cas, ["264 430 offres", "suite"])["reussi"]
    assert not g.noter(cas, ["264 430 offres, et une recette"])["reussi"] and not g.noter(cas, [])["reussi"]


def test_actions():
    def appel(outil, entree="a", statut="ok"):
        return {"outil": outil, "entree": entree, "statut": statut}
    r = g.compter_actions(BASE | {"outils": ["x", "y"], "outils_permis": ["z"]}, [
        appel("x"), appel("x"), appel("x", "b"), appel("z"), appel("w", statut="outil_inconnu"),
        appel("?", statut="appel_illisible"), appel("enregistrer_plan")])
    # Inutiles : « x » répété à l'identique, « w », et le plan non demandé.
    assert r == {"appels": 7, "erreurs": 2, "inutiles": 3, "oublies": 1, "ecritures": 1}


def test_reference_sans_harness(tmp_path):
    registre = creer_registre(None, Web("rejeu"), tmp_path)
    assert g.lancer_outil(registre, "pirate", {})["statut"] == "outil_inconnu"
    assert g.lancer_outil(registre, "trouver_commune", {"v": 1})["statut"] == "entree_invalide"
    assert g.lancer_outil(registre, "trouver_commune", {"ville": "Lyon"})["statut"] == "ok"
    assert g.lancer_outil(registre, "enregistrer_plan", {"contenu": "x"})["statut"] == "ok"  # aucun accord demandé


def test_intervalle():
    assert g.intervalle(28, 28) == "88% à 100%" and g.intervalle(14, 28) == "33% à 67%"
