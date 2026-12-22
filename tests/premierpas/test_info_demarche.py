"""Tests de la recherche, de la skill et de l'agent, sans Ollama."""
import json
import re
from datetime import date
from pathlib import Path

import pytest

from premierpas.agent import Agent
from premierpas.connaissances.recherche import Passage, Recherche, charger_passages
from premierpas.llm import ErreurLLM
from premierpas.outils import creer_registre
from premierpas.outils.executeur import Executeur
from premierpas.outils.fiches import PassageTrouve
from premierpas.routeur import PropositionLLM
from premierpas.skills.info_demarche import ABSTENTION, Phrase, forme_attendue, info_demarche, verifier_phrase
from premierpas.traces import Journal

PASSAGES = [
    Passage("chomage", "Allocation chômage", "Durée", "SP", "https://exemple.fr/chomage", "2026-12-22",
            "Il faut avoir travaillé au moins 6 mois pour toucher l'allocation chômage."),
    Passage("prime", "Prime d'activité", "Revenus", "SP", "https://exemple.fr/prime", "2026-12-22",
            "Un apprenti doit gagner plus de 1 162,80 € par mois."),
]


class FauxOllama:
    """Vecteurs fixes : axe 1 = chômage, axe 2 = prime, axe 3 = autre sujet."""

    modele_vecteurs = "faux"

    def __init__(self, *reponses, panne_vecteurs=0):
        self.reponses, self.panne_vecteurs, self.vectorisations = list(reponses), panne_vecteurs, 0

    def vectoriser(self, textes):
        self.vectorisations += 1
        if self.panne_vecteurs:
            self.panne_vecteurs -= 1
            raise ErreurLLM("éteint")
        return [[float("chômage" in t), float("prime" in t.lower()), 0.1] for t in textes]

    def generer_json(self, systeme, message, schema, max_tokens=300):
        reponse = self.reponses.pop(0)
        if isinstance(reponse, Exception):
            raise reponse
        return reponse


def redaction(*phrases, ok=True):
    return json.dumps({"phrases": [{"texte": t, "source": s} for t, s in phrases], "repond_a_la_question": ok})


@pytest.fixture
def lancer(tmp_path):
    def _lancer(question, *reponses, **options):
        client = FauxOllama(*reponses, **options)
        journal = Journal(tmp_path / "t.jsonl")
        registre = creer_registre(Recherche(client, PASSAGES, fichier_index=None))
        return info_demarche(question, Executeur(registre, "info_demarche", journal), client, journal)
    return _lancer


def test_reponse_avec_citation(lancer):
    r = lancer("Combien de mois pour le chômage ?",
               redaction(("Il faut avoir travaillé au moins 6 mois pour l'allocation chômage.", 1)))
    assert r.statut == "repondu"
    assert r.texte.endswith("[1]")
    assert [s.url for s in r.sources] == ["https://exemple.fr/chomage"]


def test_phrase_fausse_retiree_les_autres_restent(lancer):
    r = lancer("Combien de mois pour le chômage ?", redaction(
        ("Il faut avoir travaillé au moins 6 mois pour l'allocation chômage.", 1),
        ("Il faut avoir travaillé au moins 4 mois pour l'allocation chômage.", 1)))
    assert "6 mois" in r.texte and "4 mois" not in r.texte


@pytest.mark.parametrize("reponse", [
    redaction(("Il faut avoir travaillé 6 mois pour l'allocation chômage.", 1), ok=False),
    redaction(("Le permis de conduire est remboursé aux jeunes.", 9)),
    redaction(("Les vacances scolaires commencent bientôt partout.", 1)),
])
def test_abstention_si_rien_de_verifiable(lancer, reponse):
    r = lancer("Le chômage ?", reponse)
    assert (r.statut, r.sources) == ("abstention", [])


def test_abstention_sans_appeler_le_llm_si_aucun_passage_proche(lancer):
    assert lancer("Quelle est la météo ?").statut == "abstention"


def test_pannes(lancer):
    bonne = redaction(("Il faut avoir travaillé au moins 6 mois.", 1))
    assert lancer("Le chômage ?", "pas du JSON", bonne).statut == "repondu"
    assert lancer("Le chômage ?", ErreurLLM(), ErreurLLM()).statut == "erreur"
    assert lancer("Le chômage ?", bonne, panne_vecteurs=1).statut == "repondu"
    assert lancer("Le chômage ?", panne_vecteurs=9).statut == "erreur"


@pytest.mark.parametrize("texte, raison", [
    ("Un apprenti doit gagner plus de 1162,80 € par mois.", None),
    ("Un apprenti doit gagner plus de 1 144 € par mois.", "nombre absent de la source : 1144"),
])
def test_verification_des_montants(texte, raison):
    p = PASSAGES[1]
    passage = PassageTrouve(**p.__dict__, similarite=0.9)
    assert verifier_phrase(Phrase(texte=texte, source=1), [passage]) == raison


def test_index_recalcule_seulement_si_une_fiche_change(tmp_path):
    fichier, client = tmp_path / "index.json", FauxOllama()
    Recherche(client, PASSAGES, fichier).chercher("chômage")
    assert client.vectorisations == 2  # les fiches, puis la question
    Recherche(client, PASSAGES, fichier).chercher("chômage")
    assert client.vectorisations == 3  # la question seulement
    Recherche(client, PASSAGES[:1], fichier).chercher("chômage")
    assert client.vectorisations == 5


def test_fiches_completes_et_questions_coherentes():
    passages = charger_passages()
    for p in passages:
        assert p.url.startswith("https://") and p.organisation and len(p.texte) > 50
        date.fromisoformat(p.consulte_le)
        assert "NEXT STEP" not in p.texte
    fiches = {p.fiche for p in passages}
    questions = json.loads((Path(__file__).parents[2] / "premierpas/evaluation/questions.json").read_text(encoding="utf-8"))
    assert {f for q in questions for f in q["fiches"]} <= fiches


def test_agent_de_bout_en_bout_avec_une_seule_trace(tmp_path):
    vide = dict.fromkeys(PropositionLLM.model_fields)
    client = FauxOllama(json.dumps(vide | {"destination": "info_demarche"}),
                        redaction(("Il faut avoir travaillé au moins 6 mois.", 1)),
                        json.dumps(vide | {"destination": "analyser_cv", "metier_vise": "juriste"}))
    agent = Agent(client, Recherche(client, PASSAGES, fichier_index=None))
    journal = Journal(tmp_path / "t.jsonl")
    r = agent.repondre("Combien de mois pour le chômage ?", journal=journal)
    lignes = [json.loads(l) for l in journal.fichier.read_text(encoding="utf-8").splitlines()]
    assert r.sources and "[1]" in r.texte
    assert [l["evenement"] for l in lignes] == ["routage", "outil", "passages", "verification", "reponse"]
    assert {l["trace_id"] for l in lignes} == {r.trace_id}
    assert agent.repondre("Relis mon CV de juriste", journal=Journal(tmp_path / "u.jsonl")).attente.champ == "cv"


def test_mauvais_numero_de_source_corrige(lancer):
    r = lancer("prime et chômage", redaction(("Un apprenti doit gagner plus de 1 162,80 € par mois.", 1)))
    assert r.statut == "repondu" and [s.url for s in r.sources] == ["https://exemple.fr/prime"]


def test_reponse_a_cote_second_essai_sur_les_passages_utiles(lancer):
    a_cote = redaction(("Il faut avoir travaillé pour toucher l'allocation chômage.", 1))
    r = lancer("Combien de temps travailler pour le chômage ?", a_cote,
               redaction(("Il faut avoir travaillé au moins 6 mois.", 1)))
    assert "6 mois" in r.texte


def test_reponse_a_cote_puis_abstention(lancer):
    a_cote = redaction(("Il faut avoir travaillé pour toucher l'allocation chômage.", 1))
    # Aucun passage ne contient de montant : pas de second appel au LLM.
    assert lancer("Quel est le montant du chômage ?", a_cote).texte == ABSTENTION
    assert lancer("Combien de temps travailler pour le chômage ?", a_cote, a_cote).texte == ABSTENTION


@pytest.mark.parametrize("question, reponse, convient", [
    ("Combien coûte l'inscription ?", "L'inscription est gratuite.", True),
    ("Combien de temps dure l'essai ?", "Il dure 2 mois.", True), ("Combien de temps dure l'essai ?", "2 essais.", False),
    ("Suis-je obligé de m'inscrire ?", "Ce n'est pas obligatoire.", True),
])
def test_forme_attendue(question, reponse, convient):
    assert bool(re.search(forme_attendue(question), reponse.lower())) is convient


def test_pas_de_forme_imposee_aux_autres_questions():
    assert forme_attendue("Comment s'inscrire à France Travail ?") is None
