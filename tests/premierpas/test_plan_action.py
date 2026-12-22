"""Tests du plan, des dates, de l'accord avant écriture et du workflow."""
import json
import re
from datetime import date

import pytest

from premierpas.agent import Agent
from premierpas.connaissances.recherche import Recherche, charger_passages
from premierpas.etapes import CATALOGUE
from premierpas.graphe import LANGGRAPH, compiler
from premierpas.outils.echeance import ajouter_mois
from premierpas.outils.fiches import PassageTrouve
from premierpas.profil import Profil
from premierpas.routeur import PropositionLLM, lire_champ
from premierpas.skills.info_demarche import Phrase, verifier_phrase
from premierpas.skills.plan_action import choisir_etapes
from premierpas.traces import Journal

MOTEURS = [False] + ([True] if LANGGRAPH else [])
APPRENTI = dict(parcours="apprentissage", date_fin_alternance="2027-09")


def ids(aujourd_hui="2026-12", **profil):
    return {e.id: mois for mois, e in choisir_etapes(Profil(**profil), aujourd_hui)}


@pytest.mark.parametrize("depart, n, attendu", [
    ("2027-09", -9, "2026-12"), ("2027-01", -1, "2026-12"), ("2026-12", 1, "2027-01"), ("2026-12", 0, "2026-12"),
])
def test_ajouter_mois(depart, n, attendu):
    assert ajouter_mois(depart, n) == attendu


def test_dates_calculees_depuis_la_fin_du_contrat():
    plan = ids(**APPRENTI, souhait="rester")
    assert plan["parler_employeur"] == "2027-04" and plan["contrat_apprenti"] == "2027-08"
    assert plan["documents"] == plan["france_travail"] == "2027-09"


def test_date_passee_devient_maintenant():
    assert ids("2027-08", **APPRENTI, souhait="partir")["cv"] == "2027-08"


def test_etapes_selon_la_situation():
    rester, partir, etudes = (ids(**APPRENTI, souhait=s) for s in ("rester", "partir", "etudes"))
    assert "parler_employeur" in rester and "parler_employeur" not in partir
    assert "france_travail" in partir and "france_travail" not in etudes and "candidater_etudes" in etudes
    assert {"parler_employeur", "france_travail"} <= ids(**APPRENTI).keys()  # souhait inconnu : les deux voies
    pro = ids(parcours="professionnalisation", date_fin_alternance="2027-09", souhait="rester")
    assert "contrat_pro" in pro and "contrat_apprenti" not in pro  # la règle sur l'essai vise les apprentis
    classique = ids(parcours="classique", date_diplome="2026-10")
    assert not {"documents", "chomage", "parler_employeur"} & classique.keys()
    assert "cej" in classique and "cej" not in ids(parcours="classique", date_diplome="2026-10", age=27)


@pytest.mark.parametrize("etape", [e for e in CATALOGUE if e.fiche], ids=lambda e: e.id)
def test_chaque_detail_est_appuye_par_sa_fiche(etape):
    p = next(p for p in charger_passages() if (p.fiche, p.section) == etape.fiche)
    passage = PassageTrouve(**p.__dict__, similarite=1)
    for phrase in re.split(r"(?<=\.) (?=[A-ZÀ-Ý])", etape.detail):
        if not phrase.startswith("Demande-moi"):
            assert verifier_phrase(Phrase(texte=phrase, source=1), [passage]) is None, phrase


@pytest.mark.parametrize("champ, message, attendu", [
    ("date_fin_alternance", "en septembre 2027", "2027-09"), ("date_diplome", "09/2027", "2027-09"),
    ("date_diplome", "en septembre", None), ("date_diplome", "entre juin et juillet 2027", None),
    ("parcours", "un apprentissage", "apprentissage"), ("parcours", "contrat de professionnalisation", "professionnalisation"),
    ("parcours", "une alternance", None), ("souhait", "chercher ailleurs", "partir"), ("souhait", "rester", "rester"),
    ("souhait", "rester ou partir", None), ("souhait", "je ne suis pas gardé", "partir"),
    ("souhait", "mon entreprise ne me garde pas", "partir"), ("souhait", "mon entreprise me garde", "rester"),
    ("souhait", "je quitte mon entreprise", "partir"), ("souhait", "je ne veux pas rester", "partir"),
    ("souhait", "je ne veux pas quitter mon entreprise", "rester"), ("souhait", "je n'ai pas envie de partir", "rester"),
    ("souhait", "je quitte l'école", None), ("souhait", "je n'ai plus envie de rester", "partir"),
])
def test_lire_champ(champ, message, attendu):
    assert lire_champ(champ, message) == attendu


class FauxLLM:
    modele_vecteurs = "faux"

    def __init__(self, *reponses):
        self.reponses = list(reponses)

    def generer_json(self, *args, **kwargs):
        return json.dumps(dict.fromkeys(PropositionLLM.model_fields) | self.reponses.pop(0))


@pytest.fixture(params=MOTEURS, ids=lambda m: "langgraph" if m else "python")
def parler(request, tmp_path):
    def _parler(messages, *reponses_llm):
        client = FauxLLM(*reponses_llm)
        agent = Agent(client, Recherche(client, [], None), aujourd_hui=lambda: date(2026, 12, 22),
                      dossier_exports=tmp_path / "exports", langgraph=request.param)
        r, echanges = None, []
        for m in messages:
            r = agent.repondre(m, *((r.profil, r.attente) if r else ()), journal=Journal(tmp_path / "t.jsonl"))
            echanges.append(r)
        return echanges
    _parler.exports, _parler.traces = tmp_path / "exports", tmp_path / "t.jsonl"
    return _parler


PLAN = {"destination": "plan_action"}
COMPLET = PLAN | APPRENTI | {"souhait": "rester"}
MESSAGE = "Mon apprentissage finit en septembre 2027 et je veux rester dans mon entreprise"


def test_questions_puis_plan(parler):
    a, b, c, d = parler(["Je suis perdu", "apprentissage", "septembre 2027", "rester"], PLAN)
    assert [x.attente.champ for x in (a, b, c)] == ["parcours", "date_fin_alternance", "souhait"]
    assert "dans 9 mois" in d.texte and "1. Avril 2027 — Demande à ton employeur" in d.texte
    assert "donc avant septembre 2028" in d.texte
    numeros = {int(n) for n in re.findall(r"\[(\d+)\]", d.texte)}
    assert numeros == {s.numero for s in d.sources}


def test_je_ne_sais_pas_donne_un_plan_sans_date(parler):
    r = parler(["Je suis perdu", "apprentissage", "je ne sais pas", "aucune idée"], PLAN)[-1]
    assert "5 mois avant la fin — Demande à ton employeur" in r.texte


def test_rien_n_est_ecrit_sans_accord(parler):
    r = parler([MESSAGE, "non"], COMPLET)
    assert r[0].attente.champ == "export" and "je n'enregistre rien" in r[1].texte
    assert not parler.exports.exists()


def test_ecriture_apres_accord_et_contenu_absent_des_traces(parler):
    r = parler([MESSAGE, "oui"], COMPLET)[-1]
    fichier, = parler.exports.iterdir()
    assert str(fichier) in r.texte and "Avril 2027" in fichier.read_text(encoding="utf-8")
    assert "Demande à ton employeur" not in parler.traces.read_text(encoding="utf-8")


def test_un_contenu_modifie_apres_l_accord_est_refuse(parler, tmp_path):
    premier, = parler([MESSAGE], COMPLET)
    attente = premier.attente.model_copy(update={"faits": premier.attente.faits | {"contenu": "autre texte"}})
    client = FauxLLM()
    agent = Agent(client, Recherche(client, [], None), dossier_exports=tmp_path / "exports")
    r = agent.repondre("oui", premier.profil, attente, Journal(tmp_path / "u.jsonl"))
    assert "pas pu enregistrer" in r.texte and not parler.exports.exists()


def test_nouvelle_demande_au_lieu_de_oui(parler):
    r = parler([MESSAGE, "Quelle est la recette des crêpes ?"], COMPLET, {"destination": "hors_perimetre"})[-1]
    assert r.destination == "hors_perimetre" and not parler.exports.exists()


@pytest.mark.parametrize("moteur", MOTEURS)
def test_une_boucle_infinie_est_arretee(moteur):
    lancer = compiler({"a": lambda e: {}, "b": lambda e: {}}, {"a": "b", "b": "a"}, "a", moteur)
    with pytest.raises(RecursionError if moteur else RuntimeError):
        lancer({"message": "x"})


def test_information_oubliee_par_le_llm_retrouvee_dans_le_message(parler):
    r, = parler(["Je suis en contrat de professionnalisation jusqu'en août 2027 et je veux chercher ailleurs"], PLAN)
    assert (r.profil.parcours, r.profil.date_fin_alternance, r.profil.souhait) == ("professionnalisation", "2027-08", "partir")


def test_pas_garde_n_est_pas_rester_meme_si_le_llm_le_dit(parler):
    r, = parler(["Mon apprentissage finit en mai 2027 et je ne suis pas gardé"],
                PLAN | {"parcours": "apprentissage", "date_fin_alternance": "2027-05", "souhait": "rester"})
    assert r.profil.souhait == "partir" and "s'il peut te garder" not in r.texte


def test_documents_de_fin_pour_chaque_alternance():
    assert "documents" in ids(parcours="apprentissage") and "documents_pro" in ids(parcours="professionnalisation")
    assert not {"documents", "documents_pro"} & set(ids(parcours="classique"))
