"""Régressions : demandes hors périmètre et villes absentes du catalogue."""
import json
import types

import pytest

from orientation.knowledge.catalogue import charger_formations
from orientation.llm import client
from orientation.services import memoire, preferences, profil
from orientation.workflow import graphe


@pytest.fixture(autouse=True)
def bot_isole(monkeypatch, tmp_path):
    """Données temporaires et LLM simulé."""
    monkeypatch.setattr(profil, "DOSSIER", tmp_path / "sessions")
    monkeypatch.setattr(memoire, "DB", tmp_path / "memoire.sqlite3")
    monkeypatch.setattr(preferences, "DB", tmp_path / "preferences.sqlite3")
    monkeypatch.setattr(graphe, "TRACES", tmp_path / "traces")

    def faux_chat(model, messages, format=None, **_):
        contenu = (json.dumps({"skill": "discussion", "profil": {}}) if format
                   else "Réponse simulée.")
        return types.SimpleNamespace(message=types.SimpleNamespace(content=contenu))

    monkeypatch.setattr(client, "chat", faux_chat)


@pytest.mark.parametrize("message", [
    "Je cherche un stage en informatique",
    "Je veux une formation continue avec mon CPF",
    "Aide-moi à refaire mon CV",
])
def test_hors_perimetre_ne_plante_pas(message):
    resultat = graphe.traiter("hors-perimetre", message)["resultat"]
    assert resultat["statut"] == "abstention"
    assert "France Travail" in resultat["texte"]


def test_bourse_pour_un_stage_reste_une_aide():
    final = graphe.traiter("stage-erasmus", "Quelle bourse Erasmus pour un stage à l'étranger ?")
    assert final["skill"] == "aides"


@pytest.mark.parametrize("ville, domaine", [("Lyon", "droit"), ("Marseille", "informatique")])
def test_ville_absente_du_catalogue(ville, domaine):
    profil.sauvegarder("ville", graphe.ProfilEtudiant(
        niveau="bac+3", region=ville, centres_interet=[domaine]))
    resultat = graphe.traiter("ville", f"Quels masters en {domaine} ?")["resultat"]
    assert resultat["statut"] == "reponse"
    assert resultat["ids"]


def test_resultat_local_en_premier():
    profil.sauvegarder("local", graphe.ProfilEtudiant(
        niveau="bac+3", region="Rennes", centres_interet=["rh"]))
    resultat = graphe.traiter("local", "Quels masters en RH ?")["resultat"]
    catalogue = {f.id: f for f in charger_formations()}
    assert catalogue[resultat["ids"][0]].region == "Bretagne"
