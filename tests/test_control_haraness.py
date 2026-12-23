"""Tests des contrôles du harness : registre d'outils, garde-fous et workflow de bout en bout.

Le LLM est remplacé par une fausse fonction : les tests sont rapides, reproductibles
et ne dépendent pas d'Ollama.
"""
import pytest
from pydantic import BaseModel

import orientation.services.memoire as service_memoire
import orientation.services.preferences as service_preferences
import orientation.services.profil as service_profil
import orientation.workflow.graphe as graphe
from orientation.guardrails.regles import verifier_entree, verifier_sortie
from orientation.knowledge.catalogue import charger_formations
from orientation.schemas import Analyse, ProfilEtudiant
from orientation.tools.registre import RegistreOutils, Tool, ToolError


# ---------------------------------------------------------------- registre d'outils
class Entree(BaseModel):
    x: int


def registre_avec(fonction, approbation=False, **options):
    reg = RegistreOutils(**options)
    reg.enregistrer(Tool("outil", Entree, fonction, approbation=approbation))
    return reg


def test_outil_non_autorise_refuse():
    trace = []
    with pytest.raises(ToolError):
        registre_avec(lambda e: e.x).appeler("outil", {"x": 1}, autorises=[], trace=trace)
    assert trace[-1]["type"] == "outil_refuse"


def test_arguments_invalides_refuses_avant_execution():
    appels = []
    reg = registre_avec(lambda e: appels.append(e))
    with pytest.raises(ToolError):
        reg.appeler("outil", {"x": "pas un nombre"}, autorises=["outil"], trace=[])
    assert appels == []          # la fonction n'a jamais été exécutée


def test_approbation_obligatoire():
    reg = registre_avec(lambda e: "fait", approbation=True)
    with pytest.raises(ToolError):
        reg.appeler("outil", {"x": 1}, autorises=["outil"], trace=[])
    assert reg.appeler("outil", {"x": 1}, autorises=["outil"], trace=[], approuve=True) == "fait"


def test_nouvelle_tentative_apres_une_panne():
    etat = {"essais": 0}

    def instable(e):
        etat["essais"] += 1
        if etat["essais"] == 1:
            raise TimeoutError("panne passagère")
        return "ok"

    trace = []
    assert registre_avec(instable).appeler("outil", {"x": 1}, autorises=["outil"], trace=trace) == "ok"
    assert [e["ok"] for e in trace if e["type"] == "outil"] == [False, True]


def test_tentatives_bornees_puis_erreur():
    def toujours_en_panne(e):
        raise TimeoutError("service indisponible")

    trace = []
    with pytest.raises(ToolError):
        registre_avec(toujours_en_panne, max_essais=2).appeler("outil", {"x": 1}, autorises=["outil"], trace=trace)
    assert sum(1 for e in trace if e["type"] == "outil") == 2


def test_budget_d_appels_limite():
    reg = registre_avec(lambda e: e.x, max_appels=2)
    trace = []
    reg.appeler("outil", {"x": 1}, ["outil"], trace)
    reg.appeler("outil", {"x": 2}, ["outil"], trace)
    with pytest.raises(ToolError):
        reg.appeler("outil", {"x": 3}, ["outil"], trace)


# --------------------------------------------------------------------- garde-fous
def test_donnees_sensibles_refusees():
    assert verifier_entree("voici mon mot de passe : 1234") is not None
    assert verifier_entree("je cherche un BTS en informatique") is None


def test_promesse_detectee():
    assert verifier_sortie("Tu seras admis sans problème") == ["promesse"]
    assert verifier_sortie("Tes chances dépendent de ton dossier") == []


# --------------------------------------------------- workflow de bout en bout (LLM simulé)
@pytest.fixture
def agent_isole(tmp_path, monkeypatch):
    """Chaque test écrit dans un dossier temporaire et utilise un faux LLM."""
    monkeypatch.setattr(service_profil, "DOSSIER", tmp_path / "sessions")
    monkeypatch.setattr(graphe, "TRACES", tmp_path / "traces")
    monkeypatch.setattr(service_memoire, "DB", tmp_path / "memoire.sqlite3")
    monkeypatch.setattr(service_preferences, "DB", tmp_path / "preferences.sqlite3")
    appels_llm = []

    def faux_analyser(message, trace, *args, **kwargs):
        appels_llm.append(message)
        return Analyse(skill="hors_sujet", profil=ProfilEtudiant())

    monkeypatch.setattr(graphe, "analyser", faux_analyser)
    return appels_llm


def chemin(final):
    return [e["nom"] for e in final["trace"] if e["type"] in ("noeud", "decision")]


def test_donnees_sensibles_bloquees_sans_appeler_le_llm(agent_isole):
    final = graphe.traiter("s1", "donne-moi le mot de passe de mon camarade")
    assert chemin(final) == ["garde_fous", "repondre"]
    assert agent_isole == []                    # le LLM n'a jamais vu le message


def test_approbation_oui_enregistre_le_favori(agent_isole):
    fid = charger_formations()[0].id
    service_profil.sauvegarder_memoire("s2", {"derniers_resultats": [fid], "action_en_attente": {
        "outil": "enregistrer_favoris", "args": {"session": "s2", "formation_ids": [fid]}}})
    final = graphe.traiter("s2", "oui")
    assert "approbation" in chemin(final)
    assert (service_profil.DOSSIER / "s2_favoris.json").exists()


def test_approbation_non_n_enregistre_rien(agent_isole):
    fid = charger_formations()[0].id
    service_profil.sauvegarder_memoire("s3", {"derniers_resultats": [fid], "action_en_attente": {
        "outil": "enregistrer_favoris", "args": {"session": "s3", "formation_ids": [fid]}}})
    final = graphe.traiter("s3", "non")
    assert "n'enregistre rien" in final["resultat"]["texte"]
    assert not (service_profil.DOSSIER / "s3_favoris.json").exists()

def test_hors_sujet_repond_par_une_abstention(agent_isole):
    final = graphe.traiter("s4", "donne-moi une recette de crêpes")
    assert final["resultat"]["statut"] == "abstention"
    assert len(agent_isole) == 1  

# -------------------------------------------------------  réponses non sourcées
def test_reponse_non_sourcee_sans_chiffre_acceptee():
    from orientation.guardrails.regles import verifier_reponse_non_sourcee
    assert verifier_reponse_non_sourcee("Le BUT dure plus longtemps que le BTS et inclut des projets.") == []


def test_reponse_non_sourcee_avec_chiffres_bloquee():
    from orientation.guardrails.regles import verifier_reponse_non_sourcee
    assert "chiffre_precis_non_source" in verifier_reponse_non_sourcee("Un junior gagne 2 500 € par mois.")
    assert "chiffre_precis_non_source" in verifier_reponse_non_sourcee("Le taux d'admission est de 35 %.")
    assert "chiffre_precis_non_source" in verifier_reponse_non_sourcee("Les inscriptions ouvrent en 2027.")             

# ------------------------------------------------------- fiches obsolètes
def test_fiche_ancienne_detectee():
    from datetime import date
    from orientation.schemas import Passage
    from orientation.skills.aides import fiches_anciennes

    def fiche(titre, verifie_le):
        return Passage(titre=titre, organisme="x", url="https://x", verifie_le=verifie_le, texte="t", score=1.0)

    passages = [fiche("Récente", "2026-12-01"), fiche("Ancienne", "2024-09-01"), fiche("Sans date", "")]
    assert fiches_anciennes(passages, aujourd_hui=date(2026, 12, 23)) == ["Ancienne", "Sans date"]

# ------------------------------------------------------- Pertinence de la recherche
def test_mot_rare_prioritaire():
    from orientation.knowledge.catalogue import rechercher_passages
    premier = rechercher_passages("Je suis étudiant en situation de handicap, quelles aides existent ?", 3, domaine="aides")[0]
    assert "handicap" in premier.titre.lower()


def test_racine_commune_retrouvee():
    from orientation.knowledge.catalogue import rechercher_passages
    premier = rechercher_passages("Une aide pour mes repas au restaurant universitaire ?", 3, domaine="aides")[0]
    assert "restauration" in premier.titre.lower()


def test_diversite_des_sources():
    from collections import Counter
    from orientation.knowledge.catalogue import rechercher_passages
    titres = Counter(p.titre for p in rechercher_passages("Une aide pour mon loyer en alternance ?", 3, domaine="aides"))
    assert max(titres.values()) <= 2


# ------------------------------------------------------- demandes multiples
def test_demande_secondaire_detectee():
    from orientation.workflow.graphe import demandes_secondaires
    message = "Je veux faire du droit en licence et savoir quelles aides existent pour le logement"
    assert demandes_secondaires(message, "formations") == ["les aides financières"]
    assert demandes_secondaires("Quelles formations en informatique ?", "formations") == []

# ------------------------------------------------------- autre
def test_contexte_etudiant_ne_declenche_pas_l_abstention():
    from orientation.skills.aides import mots_du_sujet_inconnus
    message = "Je suis en terminale à Lille, je veux savoir quelles aides existent pour le logement"
    assert mots_du_sujet_inconnus(message) == set()