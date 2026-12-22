import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from premierpas.contrats import SKILLS
from premierpas.profil import (
    QUESTIONS, Profil, champs_manquants, fusionner, prochaine_question,
)

SCENARIOS = json.loads(
    (Path(__file__).parents[2] / "premierpas/evaluation/scenarios.json").read_text(encoding="utf-8")
)


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda s: s["id"])
def test_scenarios_du_cadrage(scenario):
    profil = Profil(**scenario["profil"])
    if scenario["destination_attendue"] in SKILLS:
        assert champs_manquants(scenario["destination_attendue"], profil) == scenario["champs_manquants"]
    else:
        assert scenario["champs_manquants"] == []


@pytest.mark.parametrize("donnees", [
    {"numero_securite_sociale": "1 99 01"},                          # champ interdit
    {"parcours": "stagiaire"},                                       # valeur inconnue
    {"date_diplome": "septembre"},                                   # mauvais format
    {"date_diplome": "2027-13"},                                     # mois impossible
    {"age": 7},
    {"parcours": "classique", "date_fin_alternance": "2027-09"},     # incohérent
])
def test_donnees_invalides_refusees(donnees):
    with pytest.raises(ValidationError):
        Profil(**donnees)


def test_champ_vide_devient_inconnu():
    assert Profil(ville="   ", parcours="") == Profil()


def test_fusion_complete_sans_effacer():
    fusion = fusionner(Profil(ville="Lyon", age=23), Profil(ville="Paris", metier_vise="data analyst"))
    assert fusion == Profil(ville="Paris", age=23, metier_vise="data analyst")


def test_correction_du_parcours_retire_la_date_d_alternance():
    ancien = Profil(parcours="apprentissage", date_fin_alternance="2027-09")
    assert fusionner(ancien, Profil(parcours="classique")) == Profil(parcours="classique")


def test_questions_du_plan_selon_le_parcours():
    assert champs_manquants("plan_action", Profil(parcours="classique")) == ["date_diplome"]
    assert champs_manquants("plan_action", Profil(parcours="apprentissage")) == [
        "date_fin_alternance", "souhait"]


def test_une_question_a_la_fois_puis_aucune():
    assert prochaine_question("explorer_emploi", Profil()) == QUESTIONS["metier_vise"]
    assert prochaine_question("explorer_emploi", Profil(metier_vise="data analyst", ville="Lyon")) is None


@pytest.mark.parametrize("parcours", [None, "classique", "apprentissage", "professionnalisation"])
@pytest.mark.parametrize("skill", SKILLS)
def test_chaque_champ_demande_a_une_question(skill, parcours):
    assert set(champs_manquants(skill, Profil(parcours=parcours))) <= set(QUESTIONS)
