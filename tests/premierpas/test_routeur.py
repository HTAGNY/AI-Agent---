"""Tests du routeur avec un faux LLM : rapides, sans Ollama, toujours identiques."""
import json
from pathlib import Path

import pytest

from premierpas.guardrails import contient_donnee_sensible, demande_d_agir
from premierpas.llm import ErreurLLM
from premierpas.profil import QUESTIONS, Profil
from premierpas.routeur import MENU, PropositionLLM, corriger_destination, lire_champ, router

SCENARIOS = json.loads(
    (Path(__file__).parents[2] / "premierpas/evaluation/scenarios.json").read_text(encoding="utf-8")
)


class FauxLLM:
    """Renvoie des réponses écrites d'avance et compte les appels."""

    def __init__(self, *reponses):
        self.reponses, self.appels = list(reponses), 0

    def generer_json(self, systeme, message, schema):
        self.appels += 1
        reponse = self.reponses.pop(0)
        if isinstance(reponse, Exception):
            raise reponse
        return reponse


def proposition(destination, **infos):
    vide = dict.fromkeys(PropositionLLM.model_fields)
    return json.dumps(vide | {"destination": destination} | infos)


def test_phrase_complete_sans_question():
    llm = FauxLLM(proposition("plan_action", parcours="apprentissage",
                              date_fin_alternance="2027-09", souhait="rester"))
    d = router("Mon apprentissage finit en septembre 2027 et j'aimerais rester", llm)
    assert d.destination == "plan_action"
    assert d.profil == Profil(parcours="apprentissage", date_fin_alternance="2027-09", souhait="rester")
    assert d.message_agent is None


def test_information_manquante_declenche_une_question():
    d = router("Je cherche un poste de data analyst", FauxLLM(proposition("explorer_emploi", metier_vise="data analyst")))
    assert d.message_agent == QUESTIONS["ville"]


@pytest.mark.parametrize("message, inventions", [
    ("J'ai mon diplôme, je suis perdu", {"parcours": "classique", "souhait": "rester", "age": 23}),
    ("Je cherche un emploi", {"ville": "Paris", "metier_vise": "data analyst"}),
    ("Mon alternance finit en septembre", {"parcours": "apprentissage", "date_fin_alternance": "2026-09"}),
    ("Je gagne 1 500 € et j'ai 23 stylos", {"age": 23}),
])
def test_informations_inventees_rejetees(message, inventions):
    d = router(message, FauxLLM(proposition("plan_action", **inventions)))
    assert d.profil == Profil()
    assert len(d.alertes) == len(inventions)


def test_nouvel_essai_apres_une_reponse_invalide():
    llm = FauxLLM('{"destination": "skill_inventee"}', proposition("info_demarche"))
    d = router("Comment fonctionne un CDI ?", llm)
    assert (d.destination, d.origine, llm.appels) == ("info_demarche", "llm", 2)


def test_llm_en_panne_affiche_le_menu_apres_deux_essais():
    llm = FauxLLM(ErreurLLM("éteint"), ErreurLLM("éteint"), proposition("info_demarche"))
    d = router("Comment fonctionne un CDI ?", llm)
    assert (d.destination, d.origine, d.message_agent, llm.appels) == ("a_clarifier", "secours", MENU, 2)


@pytest.mark.parametrize("message", [
    "", "   ", "a" * 2001,
    "Mon numéro est 2 99 05 75 123 456 78",
    "Voici mon IBAN FR76 3000 6000 0112 3456 7890 189",
    "mon mot de passe est azerty",
    "Postule à ma place sur cette offre.",
])
def test_regles_sans_appel_au_llm(message):
    llm = FauxLLM()
    d = router(message, llm)
    assert d.origine == "regle" and d.message_agent and llm.appels == 0


def test_pas_de_faux_positifs():
    assert not contient_donnee_sensible("J'ai oublié mon mot de passe France Travail")
    assert not contient_donnee_sensible("Je veux contribuer, appelle-moi au 06 12 34 56 78")
    assert not demande_d_agir("Peux-tu relire mon CV avant que je l'envoie ?")


def test_le_profil_connu_est_conserve():
    d = router("Et à Lyon ?", FauxLLM(proposition("explorer_emploi", ville="Lyon")), Profil(metier_vise="data analyst"))
    assert d.profil == Profil(metier_vise="data analyst", ville="Lyon")
    assert d.message_agent is None


def test_exemples_du_prompt_absents_de_l_evaluation():
    from premierpas.routeur import CONSIGNE
    assert not [s["id"] for s in SCENARIOS if s["message"] in CONSIGNE]


@pytest.mark.parametrize("message, attendue", [
    ("Peux-tu relire mon CV ?", "analyser_cv"), ("Mon CV correspond-il à cette annonce ?", "analyser_cv"),
    ("Puis-je toucher la prime d'activité ?", "verifier_aide"), ("L'APL, c'est pour moi ?", "verifier_aide"),
    ("Un CDD doit-il avoir un motif ?", "info_demarche"), ("Aurai-je le chômage ? J'ai fini un CDD", "verifier_aide"),
    ("Comment je demande la prime d'activité ?", "info_demarche"), ("C'est quoi le CEJ ?", "info_demarche"),
    # Ce qui doit rester refusé, même avec un mot de notre domaine.
    ("Envoie mon CV à cette entreprise", "hors_perimetre"), ("Écris un poème sur le chômage", "hors_perimetre"),
    ("Mon patron ne me paie pas mon CDI, que faire ?", "hors_perimetre"),
    ("Quel temps fera-t-il demain ?", "hors_perimetre"),
])
def test_destination_corrigee(message, attendue):
    assert corriger_destination("hors_perimetre", message) == attendue


def test_une_destination_precise_n_est_pas_corrigee():
    assert corriger_destination("plan_action", "Puis-je avoir le chômage ? Par quoi commencer ?") == "plan_action"


def test_correction_visible_dans_les_alertes():
    d = router("Un CDD doit-il avoir un motif ?", FauxLLM(proposition("hors_perimetre")))
    assert d.destination == "info_demarche" and d.message_agent is None and "corrigée" in d.alertes[0]


@pytest.mark.parametrize("message, attendue", [
    ("Un employeur peut-il renouveler un CDD deux fois ?", "info_demarche"),
    ("Où trouver un CDI à Lille ?", "explorer_emploi"), ("Peut-on trouver des offres en CDI à Lyon ?", "explorer_emploi"),
])
def test_regle_de_contrat_ou_recherche_d_offres(message, attendue):
    assert corriger_destination("explorer_emploi", message) == attendue


@pytest.mark.parametrize("champ", ["metier_vise", "ville"])
def test_je_ne_sais_pas_n_est_ni_un_metier_ni_une_ville(champ):
    assert lire_champ(champ, "je ne sais pas") is None
