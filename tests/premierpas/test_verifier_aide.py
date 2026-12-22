"""Tests des règles, du dialogue et de la confidentialité de `verifier_aide`."""
import json

import pytest

from premierpas.agent import ANNULE, Agent
from premierpas.aides.regles import AIDES, REGLES
from premierpas.aides.situation import QUESTIONS_AIDE, Situation, lire_message, lire_reponse
from premierpas.connaissances.recherche import Recherche
from premierpas.llm import ErreurLLM
from premierpas.outils.aides import EntreeAide, evaluer_aide
from premierpas.routeur import PropositionLLM
from premierpas.traces import Journal


def verdict(aide, inconnus=(), **faits):
    r = evaluer_aide(EntreeAide(aide=aide, situation=Situation(**faits), inconnus=inconnus))
    return r["verdict"], r.get("champ_manquant")


ARE = dict(fin_involontaire=True, fin_recente=True, age=24)
MOBILI = dict(statut="alternant", age=24, entreprise_privee=True, salaire_brut=1500, logement_rapproche=True,
              logement_eloigne=True, delai_mobili=True)
OUI, NON = ("potentiellement_eligible", None), ("non_eligible", None)


@pytest.mark.parametrize("aide, faits, attendu", [
    ("allocation_chomage", ARE | {"mois_travailles": 6}, OUI),
    ("allocation_chomage", ARE | {"mois_travailles": 5, "jamais_indemnise": True}, OUI),
    ("allocation_chomage", ARE | {"mois_travailles": 5, "jamais_indemnise": False}, NON),
    ("allocation_chomage", ARE | {"mois_travailles": 5}, ("a_completer", "jamais_indemnise")),
    ("allocation_chomage", ARE | {"mois_travailles": 4}, NON),
    ("allocation_chomage", {"fin_involontaire": False}, NON),
    ("prime_activite", dict(age=17), NON),
    ("prime_activite", dict(age=18, statut="alternant", revenu_net=1162.81), OUI),
    ("prime_activite", dict(age=18, statut="alternant", revenu_net=1162.80, parent_isole=False), NON),
    ("prime_activite", dict(age=18, statut="alternant", revenu_net=900, parent_isole=True), OUI),
    ("prime_activite", dict(age=24, statut="salarie", revenu_net=900), OUI),
    ("prime_activite", dict(age=24, statut="sans_emploi", revenu_net=0), NON),
    ("contrat_engagement_jeune", dict(age=25, statut="sans_emploi"), OUI),
    ("contrat_engagement_jeune", dict(age=30, statut="sans_emploi"), NON),
    ("contrat_engagement_jeune", dict(age=22, statut="etudiant"), NON),
    ("mobili_jeune", MOBILI, OUI),
    ("mobili_jeune", MOBILI | {"age": 30}, NON),
    ("mobili_jeune", MOBILI | {"salaire_brut": 2276.82}, OUI),
    ("mobili_jeune", MOBILI | {"salaire_brut": 2276.83}, NON),
    ("aide_logement", dict(locataire=False), NON),
    ("aide_logement", dict(locataire=True, residence_principale=True, proprietaire_hors_famille=True), OUI),
])
def test_seuils(aide, faits, attendu):
    assert verdict(aide, **faits) == attendu


def test_26_ans_pour_le_cej_reste_a_verifier():
    r = evaluer_aide(EntreeAide(aide="contrat_engagement_jeune", situation=Situation(age=26, statut="sans_emploi")))
    assert r["verdict"] == "potentiellement_eligible"
    assert r["conditions"][0]["etat"] == "a_verifier"


@pytest.mark.parametrize("aide", AIDES)
def test_chaque_aide_se_termine_meme_sans_aucune_reponse(aide):
    inconnus = []
    while (r := verdict(aide, inconnus))[0] == "a_completer":
        assert r[1] in QUESTIONS_AIDE and r[1] not in inconnus
        inconnus.append(r[1])
    assert r == OUI and REGLES[aide].url.startswith("https://")


@pytest.mark.parametrize("champ, message, attendu", [
    ("revenu_net", "1 500 €", 1500), ("revenu_net", "environ 1162,80", 1162.80), ("revenu_net", "rien", 0),
    ("revenu_net", "25 000 par an", None), ("revenu_net", "entre 900 et 1200", None),
    ("mois_travailles", "8 mois", 8), ("mois_travailles", "1 an et 3 mois", 15), ("mois_travailles", "deux ans", 24),
    ("statut", "je suis en apprentissage", "alternant"), ("statut", "je ne suis plus étudiant", None),
    ("statut", "sans emploi", "sans_emploi"), ("statut", "étudiant salarié", None),
    ("locataire", "Oui !", True), ("locataire", "non", False), ("locataire", "peut-être", None),
    ("age", "j'ai 23 ans", 23),
])
def test_lecture_des_reponses(champ, message, attendu):
    assert lire_reponse(champ, message) == attendu


@pytest.mark.parametrize("message, attendu", [
    ("J'ai 23 ans et je gagne 1 500 € net, j'ai droit à la prime d'activité ?", {"revenu_net": 1500}),
    ("Je gagne 1500 € brut par mois", {"salaire_brut": 1500}),
    ("Je gagne 1500 €", {}),
    ("Je gagne 25 000 € net par an", {}),
    ("Mon loyer est de 600 €", {}),
    ("J'ai travaillé 8 mois", {"mois_travailles": 8}),
])
def test_faits_lus_dans_la_demande(message, attendu):
    assert lire_message(message) == attendu


class FauxLLM:
    modele_vecteurs = "faux"

    def __init__(self, *reponses):
        self.reponses = list(reponses)

    def generer_json(self, *args, **kwargs):
        reponse = self.reponses.pop(0)
        if isinstance(reponse, Exception):
            raise reponse
        return json.dumps(reponse)


def route(destination="verifier_aide", **infos):
    return dict.fromkeys(PropositionLLM.model_fields) | {"destination": destination} | infos


@pytest.fixture
def parler(tmp_path):
    """Conversation complète ; les traces restent consultables dans `parler.fichier`."""
    def _parler(messages, *reponses_llm):
        agent, r = Agent(client := FauxLLM(*reponses_llm), Recherche(client, [], None)), None
        echanges = []
        for m in messages:
            r = agent.repondre(m, *((r.profil, r.attente) if r else ()), journal=Journal(_parler.fichier))
            echanges.append(r)
        return echanges
    _parler.fichier = tmp_path / "t.jsonl"
    return _parler


def test_dialogue_complet_sans_fuite_du_revenu(parler):
    *questions, fin = parler(["J'ai droit à la prime d'activité ?", "23", "alternant", "1 234 €"], route())
    assert [q.attente.champ for q in questions] == ["age", "statut", "revenu_net"]
    assert fin.texte.startswith("Pour la prime d'activité, tu es potentiellement éligible.") and fin.attente is None
    assert fin.sources[0].url.endswith("F33375")
    assert fin.profil.age == 23
    traces = parler.fichier.read_text(encoding="utf-8")
    assert "[privé]" in traces and "1234" not in traces and "1 234" not in traces


def test_information_deja_donnee_non_redemandee(parler):
    r, = parler(["J'ai 23 ans et je gagne 1 500 € net, j'ai droit à la prime d'activité ?"], route(age=23))
    assert r.attente.champ == "statut"


def test_arret_des_la_premiere_condition_non_remplie(parler):
    r = parler(["J'ai droit au chômage ?", "non"], route())[-1]
    assert "Condition non remplie" in r.texte and r.attente is None


def test_je_ne_sais_pas_devient_a_verifier(parler):
    r = parler(["J'ai droit à l'APL ?", "oui", "je ne sais pas", "oui"], route())[-1]
    assert "Reste à vérifier : y habiter à titre principal" in r.texte


def test_reponse_incomprise_reposee_une_seule_fois(parler):
    _, relance, menu = parler(["J'ai droit à l'APL ?", "bof", "bof"], route(), route("a_clarifier"))
    assert "pas compris" in relance.texte and relance.attente.relance
    assert menu.destination == "a_clarifier"


def test_nouvelle_demande_pendant_une_question(parler):
    r = parler(["J'ai droit à l'APL ?", "Quelle est la recette des crêpes ?"], route(), route("hors_perimetre"))[-1]
    assert r.destination == "hors_perimetre" and r.attente is None


def test_annuler_et_donnee_sensible(parler):
    _, sensible, stop = parler(["J'ai droit à l'APL ?", "2 99 05 75 123 456 78", "stop"], route())
    assert sensible.destination == "donnee_sensible" and sensible.attente.champ == "locataire"
    assert stop.texte == ANNULE and stop.attente is None


def test_aide_choisie_par_le_llm_ou_par_la_personne(parler):
    r, = parler(["Un coup de pouce pour payer mon appartement ?"], route(), {"aide": "aide_logement"})
    assert r.attente.aide == "aide_logement"
    choix, suite = parler(["J'ai droit à quoi ?", "le CEJ"], route(), {"aide": "aucune"})
    assert choix.attente.champ == "aide" and suite.attente.aide == "contrat_engagement_jeune"
    panne, = parler(["J'ai droit à quoi ?"], route(), ErreurLLM())
    assert panne.attente.champ == "aide"
