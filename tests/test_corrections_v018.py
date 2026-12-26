"""Régressions v0.18.0 : ancrage des réponses, vie privée, registre, conversation."""
import json
import types

import pytest

from orientation.guardrails.regles import filtrer_phrases_non_ancrees, verifier_entree
from orientation.llm import client
from orientation.schemas import ProfilEtudiant, RechercheTexte
from orientation.services import memoire, preferences, profil
from orientation.skills.aides import SkillAides
from orientation.skills.base import Contexte
from orientation.tools.outils import creer_registre
from orientation.tools.registre import RegistreOutils, Tool, ToolError
from orientation.workflow import graphe


def llm_qui_repond(monkeypatch, analyse: dict, texte: str = "Réponse simulée."):
    """Faux LLM : JSON d'analyse quand un schéma est demandé, sinon le texte donné."""
    def faux_chat(model, messages, format=None, **_):
        contenu = json.dumps(analyse) if format else texte
        return types.SimpleNamespace(message=types.SimpleNamespace(content=contenu))
    monkeypatch.setattr(client, "chat", faux_chat)


@pytest.fixture(autouse=True)
def donnees_isolees(monkeypatch, tmp_path):
    monkeypatch.setattr(profil, "DOSSIER", tmp_path / "sessions")
    monkeypatch.setattr(memoire, "DB", tmp_path / "memoire.sqlite3")
    monkeypatch.setattr(preferences, "DB", tmp_path / "preferences.sqlite3")
    monkeypatch.setattr(graphe, "TRACES", tmp_path / "traces")
    return tmp_path


# ----------------------------------------------------------- ancrage des réponses RAG
def test_phrase_avec_montant_invente_retiree():
    sources = "La bourse comporte 8 échelons. Le montant annuel va de 1 454 € à 6 335 €."
    texte = "La bourse comporte 8 échelons. Elle est versée en 10 mensualités."
    filtre, retirees = filtrer_phrases_non_ancrees(texte, sources)
    assert filtre == "La bourse comporte 8 échelons."
    assert retirees == ["Elle est versée en 10 mensualités."]


def test_nombres_des_sources_et_reperes_d_etudes_acceptes():
    sources = "Le montant annuel va de 1 454 € à 6 335 €. Demande avant le 31 mai."
    texte = "- Le montant va de 1454 € à 6335 €.\n- Fais ta demande en L2 ou en 2e année (Bac+2) avant le 31 mai."
    filtre, retirees = filtrer_phrases_non_ancrees(texte, sources)
    assert retirees == [] and filtre == texte


def test_aides_s_abstient_si_tout_est_invente(monkeypatch):
    llm_qui_repond(monkeypatch, {}, "La bourse sur critères sociaux est de 9 999 € par mois.")
    reg, trace = creer_registre(), []
    ctx = Contexte("Comment demander une bourse sur critères sociaux ?", ProfilEtudiant(),
                   lambda nom, args: reg.appeler(nom, args, ["rechercher_aides"], trace), trace)
    resultat = SkillAides().executer(ctx)
    assert resultat.statut == "abstention"
    assert any(e.get("probleme") == "chiffre_non_source" for e in trace)


def test_aides_ecarte_les_extraits_faibles(monkeypatch):
    llm_qui_repond(monkeypatch, {}, "Erasmus+ finance des mobilités d'études.")
    reg, trace = creer_registre(), []
    ctx = Contexte("Je suis en master, est-ce que je peux avoir une aide pour partir en Erasmus ?",
                   ProfilEtudiant(), lambda nom, args: reg.appeler(nom, args, ["rechercher_aides"], trace), trace)
    resultat = SkillAides().executer(ctx)
    assert resultat.statut == "reponse"
    assert all("Erasmus" in s for s in resultat.sources)      # la fiche « bourse » hors sujet est écartée


# ----------------------------------------------------------- vie privée
@pytest.mark.parametrize("message", [
    "mon numéro c'est 1 99 05 75 123 456 78",
    "voici ma carte 4970 1012 3456 7890",
    "mon IBAN FR76 3000 6000 0112 3456 7890 189",
])
def test_donnees_sensibles_ecrites_avec_espaces_refusees(message):
    assert verifier_entree(message) is not None


@pytest.mark.parametrize("message", ["mon numéro de téléphone est 06 12 34 56 78", "je suis en L2 et j'ai 19 ans"])
def test_messages_ordinaires_acceptes(message):
    assert verifier_entree(message) is None


def test_message_refuse_absent_des_traces(monkeypatch, donnees_isolees):
    llm_qui_repond(monkeypatch, {"skill": "discussion", "profil": {}})
    graphe.traiter("prive", "Mon numéro de sécurité sociale est 1 99 05 75 123 456 78")
    contenu = (donnees_isolees / "traces" / "prive.jsonl").read_text(encoding="utf-8")
    assert "123 456" not in contenu and "message refusé" in contenu


# ----------------------------------------------------------- registre d'outils
def registre(fonction, sortie=None) -> RegistreOutils:
    reg = RegistreOutils(max_appels=3)
    reg.enregistrer(Tool("outil", RechercheTexte, fonction, sortie=sortie))
    return reg


def test_erreur_definitive_non_reessayee():
    trace = []
    with pytest.raises(ToolError):
        registre(lambda e: (_ for _ in ()).throw(ValueError("identifiant inconnu"))).appeler(
            "outil", {"question": "bourse"}, ["outil"], trace)
    assert [e["essai"] for e in trace if e["type"] == "outil"] == [1]


def test_sortie_invalide_refusee():
    trace = []
    with pytest.raises(ToolError):
        registre(lambda e: "pas une liste", sortie=list[int]).appeler("outil", {"question": "bourse"}, ["outil"], trace)
    assert trace[-1]["type"] == "outil_sortie_invalide"


def test_appels_refuses_comptent_dans_le_budget():
    reg, trace = registre(lambda e: []), []
    for _ in range(3):
        with pytest.raises(ToolError):
            reg.appeler("outil_inconnu", {"question": "bourse"}, ["outil"], trace)
    with pytest.raises(ToolError, match="budget"):
        reg.appeler("outil", {"question": "bourse"}, ["outil"], trace)


# ----------------------------------------------------------- conversation
def test_nouvelle_demande_apres_une_question_non_confisquee(monkeypatch):
    llm_qui_repond(monkeypatch, {"skill": "formations", "profil": {}})
    assert graphe.traiter("sujet", "Je cherche une formation")["resultat"]["statut"] == "clarification"
    llm_qui_repond(monkeypatch, {"skill": "aides", "profil": {}}, "Les bourses sur critères sociaux existent.")
    final = graphe.traiter("sujet", "et pour les bourses ?")
    assert final["skill"] == "aides"
    assert any(e.get("nom") == "changement_de_sujet" for e in final["trace"])


def test_reponse_courte_reste_rattachee_a_la_question(monkeypatch):
    llm_qui_repond(monkeypatch, {"skill": "formations", "profil": {}})
    graphe.traiter("courte", "Je cherche une formation")
    llm_qui_repond(monkeypatch, {"skill": "discussion", "profil": {}})
    assert graphe.traiter("courte", "informatique")["skill"] == "formations"


def test_quitter_paris_n_impose_pas_l_ile_de_france(monkeypatch):
    llm_qui_repond(monkeypatch, {"skill": "formations", "profil": {"centres_interet": ["informatique"]}})
    final = graphe.traiter("lyon", "Je veux quitter Paris pour étudier l'informatique à Lyon")
    assert final["profil"]["region"] != "Île-de-France"
    assert "Île-de-France" not in preferences.charger("lyon").get("regions", [])


def test_etudier_a_paris_reste_une_preference(monkeypatch):
    llm_qui_repond(monkeypatch, {"skill": "formations", "profil": {"centres_interet": ["informatique"]}})
    final = graphe.traiter("paris", "Je veux étudier l'informatique à Paris")
    assert final["profil"]["region"] == "Île-de-France"


# ----------------------------------------------------------- appels au LLM
def test_pas_de_second_essai_apres_un_delai_depasse(monkeypatch):
    appels = []
    def lent(**_):
        appels.append(1)
        raise TimeoutError("timed out")
    monkeypatch.setattr(client, "chat", lent)
    assert client.analyser("Je cherche une bourse", []) is None
    assert len(appels) == 1


def test_contexte_d_analyse_limite_et_sans_doublon(monkeypatch):
    recu = {}
    def espion(model, messages, format=None, **_):
        recu["contenu"] = messages[-1]["content"]
        return types.SimpleNamespace(message=types.SimpleNamespace(content=json.dumps({"skill": "aides", "profil": {}})))
    monkeypatch.setattr(client, "chat", espion)
    historique = [{"role": "user", "content": f"message {i}"} for i in range(30)]
    client.analyser("bourse ?", [], historique=historique, memoire_durable={"profil": {"niveau": "bac+1"}})
    assert "message 29" in recu["contenu"] and "message 23" not in recu["contenu"]
    assert "memoire_durable" not in recu["contenu"]
