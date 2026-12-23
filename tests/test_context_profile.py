import json
import types
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from orientation.schemas import ProfilEtudiant
# Le client Ollama est simulé : les tests ne nécessitent ni serveur ni dépendance réseau.
sys.modules.setdefault("ollama", types.SimpleNamespace(chat=lambda **kwargs: None))
from orientation.llm import client


def test_analyser_transmet_profil_et_historique(monkeypatch):
    captured = {}

    class Message:
        content = json.dumps({"skill": "formations", "profil": {}})

    class Response:
        message = Message()

    def fake_chat(**kwargs):
        captured["messages"] = kwargs["messages"]
        return Response()

    monkeypatch.setattr(client, "chat", fake_chat)
    profil = ProfilEtudiant(niveau="bac+2", centres_interet=["informatique"], region="Île-de-France")
    historique = [{"role": "user", "content": "Je suis en BUT"}]
    result = client.analyser("Quelles formations après mon diplôme ?", [], profil=profil, historique=historique)

    assert result.skill == "formations"
    prompt = captured["messages"][1]["content"]
    assert '"niveau": "bac+2"' in prompt
    assert '"informatique"' in prompt
    assert "Je suis en BUT" in prompt


def test_skill_discussion_repond_avec_contexte(monkeypatch):
    from orientation.skills import discussion
    from orientation.skills.base import Contexte

    monkeypatch.setattr(discussion, "repondre_conversation", lambda message, profil, historique, trace, **kwargs: "Oui, on peut comparer les deux parcours.")
    ctx = Contexte("Quelle différence entre BUT et BTS ?", ProfilEtudiant(niveau="terminale_generale"), lambda *_: None, [], historique=[{"role": "user", "content": "J'aime l'informatique"}])
    result = discussion.SkillDiscussion().executer(ctx)
    assert result.statut == "reponse"
    assert "comparer" in result.texte
