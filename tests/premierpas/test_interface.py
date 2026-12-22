"""Tests de l'affichage et de la page Streamlit, avec un faux LLM."""
import json
from pathlib import Path

import pytest

from premierpas.affichage import (avec_fichier_temporaire, construire_profil, en_markdown, message_visible,
                                  reponses_rapides, resumer_trace)
from premierpas.contrats import Attente
from premierpas.outils.document import trouver_chemin
from premierpas.routeur import PropositionLLM, lire_champ
from premierpas.aides.situation import QUESTIONS_AIDE, lire_reponse, ne_sait_pas

APP = str(Path(__file__).parents[2] / "app.py")


def test_markdown_exterieur_neutralise():
    r = en_markdown("![x](https://pirate.fr/a.png) **gras** <b> 5 $ et 6 $ [1]")
    assert "![" not in r and "**" not in r and "\\<b\\>" in r and "\\$" in r and "\\[1\\]" in r
    assert en_markdown("1. a\n   https://a.fr/b_c?d=1") == "1. a  \n   <https://a.fr/b_c?d=1>"


def test_phrase_apres_une_liste_separee():
    assert en_markdown("Offres\n1. a\n   détail\n2. b\nFin") == "Offres  \n1. a  \n   détail  \n2. b  \n  \nFin"


@pytest.mark.parametrize("champ", ["parcours", "souhait", "statut", *(c for c, q in QUESTIONS_AIDE.items() if "(oui" in q)])
def test_chaque_bouton_est_compris_par_l_agent(champ):
    boutons = reponses_rapides(Attente(champ=champ))
    lire = lire_champ if champ in ("parcours", "souhait") else lire_reponse
    assert boutons
    for texte in boutons:
        assert ne_sait_pas(texte) or lire(champ, texte) is not None, texte


def test_messages_visibles():
    cv = Attente(skill="analyser_cv", champ="cv")
    assert message_visible("Camille Durand\ncomptable", cv) == "(texte du CV envoyé)"
    assert message_visible("mon IBAN FR76 3000 6000 0112 3456 7890 189", None) == "mon IBAN [masqué]"
    assert message_visible("bonjour", None) == "bonjour"


def test_fichier_depose_puis_supprime():
    vu = avec_fichier_temporaire("../../CV de Camille.PDF", b"abc", lambda c: (c, Path(c).read_bytes(), trouver_chemin(c)))
    assert vu[1] == b"abc" and vu[2] == vu[0] and vu[0].endswith("document.pdf") and not Path(vu[0]).exists()


def test_profil_du_formulaire():
    profil, _ = construire_profil({"parcours": "apprentissage", "date_fin_alternance": "septembre 2027", "ville": "", "age": None})
    assert (profil.date_fin_alternance, profil.ville) == ("2027-09", None)
    assert "mois et l'année" in construire_profil({"date_diplome": "bientôt"})[1]
    assert "classique" in construire_profil({"parcours": "classique", "date_fin_alternance": "mai 2027"})[1]


# --- La page elle-même -------------------------------------------------------

class FauxOllama:
    modele, modele_vecteurs = "faux", "faux"
    reponse = {"destination": "plan_action"}

    def probleme(self):
        return None

    def generer_json(self, *args, **kwargs):
        return json.dumps(dict.fromkeys(PropositionLLM.model_fields) | self.reponse)


@pytest.fixture
def page(monkeypatch, tmp_path):
    st = pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest
    monkeypatch.setattr("premierpas.llm.ClientOllama", FauxOllama)
    monkeypatch.setattr("premierpas.web.charger_env", lambda: None)
    monkeypatch.setattr("premierpas.connaissances.recherche.Recherche", lambda client: None)
    monkeypatch.setattr("premierpas.traces.Journal.__init__.__defaults__", (tmp_path / "t.jsonl",))
    monkeypatch.setattr("premierpas.agent.Agent.__init__.__defaults__",
                        tuple(tmp_path / "exports" if isinstance(d, Path) else d
                              for d in __import__("premierpas.agent").agent.Agent.__init__.__defaults__))
    st.cache_resource.clear()
    st.cache_data.clear()
    yield AppTest.from_file(APP, default_timeout=20).run()
    st.cache_resource.clear()
    st.cache_data.clear()


def bouton(page, texte):
    return next(b for b in page.button if b.label.startswith(texte))


def dernier(page):
    return " ".join(m.value for m in page.chat_message[-1].markdown)


def test_plan_complet_par_boutons_puis_accord(page, tmp_path):
    assert not page.exception
    page.chat_input[0].set_value("Je suis perdu").run()
    bouton(page, "Apprentissage").click().run()
    page.chat_input[0].set_value("septembre 2040").run()
    bouton(page, "Rester").click().run()
    assert "Avril 2040" in dernier(page) and "Sources" in dernier(page)
    assert "septembre 2040" in [t.value.lower() for t in page.text_input]  # profil relevé, visible à gauche
    assert not (tmp_path / "exports").exists()
    bouton(page, "Oui, enregistrer").click().run()
    assert not page.exception and len(list((tmp_path / "exports").iterdir())) == 1
    assert not any(b.label.startswith("Oui") for b in page.button)


def test_nouvelle_conversation_puis_effacement(page):
    page.chat_input[0].set_value("Je suis perdu").run()
    bouton(page, "Apprentissage").click().run()
    bouton(page, "Nouvelle conversation").click().run()
    assert not page.chat_message and page.session_state.attente is None
    assert page.session_state.profil.parcours == "apprentissage"  # le profil sert à la conversation suivante
    bouton(page, "Effacer").click().run()
    assert page.session_state.profil.parcours is None


def test_formulaire_met_a_jour_le_profil(page):
    page.text_input[2].set_value("comptable")
    bouton(page, "Mettre à jour").click().run()
    assert not page.exception and page.session_state.profil.metier_vise == "comptable"


def test_un_exemple_lance_la_conversation(page):
    bouton(page, "Savoir quoi faire").click().run()
    assert not page.exception and "se termine" in dernier(page) and page.session_state.profil.parcours == "apprentissage"


def test_erreur_imprevue_ne_casse_pas_la_page(page, monkeypatch):
    monkeypatch.setattr("premierpas.agent.Agent.repondre", lambda *a: 1 / 0)
    page.chat_input[0].set_value("bonjour").run()
    assert not page.exception and "erreur est survenue" in dernier(page)


# --- Mémoire ------------------------------------------------------------------

def rouvrir():
    from streamlit.testing.v1 import AppTest
    return AppTest.from_file(APP, default_timeout=20).run()


def jusqu_au_plan(page):
    page.chat_input[0].set_value("Je suis perdu").run()
    bouton(page, "Apprentissage").click().run()
    page.chat_input[0].set_value("septembre 2040").run()
    return bouton(page, "Rester").click().run()


def garder(page):
    return next(t for t in page.toggle if t.label.startswith("Garder"))


def test_sans_accord_rien_n_est_garde(page, tmp_path):
    jusqu_au_plan(page)
    assert not (tmp_path / "memoire").exists() and not rouvrir().chat_message


def test_reprise_au_milieu_d_une_question_puis_accord(page, tmp_path):
    garder(page).set_value(True).run()
    jusqu_au_plan(page)
    page.checkbox[0].check().run()

    autre = rouvrir()  # nouvelle page : comme après une fermeture
    assert not autre.exception and "Avril 2040" in dernier(autre)
    assert autre.checkbox[0].value and "1 étape(s) faite(s)" in " ".join(c.value for c in autre.caption)
    bouton(autre, "Oui, enregistrer").click().run()  # l'accord demandé avant la fermeture reste valable
    assert len(list((tmp_path / "exports").iterdir())) == 1


def test_couper_la_memoire_efface_le_fichier(page, tmp_path):
    garder(page).set_value(True).run()
    assert (tmp_path / "memoire" / "etat.json").exists()
    garder(page).set_value(False).run()
    assert not (tmp_path / "memoire" / "etat.json").exists()


def test_un_autre_onglet_ne_recree_pas_un_etat_efface(page, tmp_path):
    garder(page).set_value(True).run()
    autre = rouvrir()
    bouton(page, "Effacer").click().run()
    autre.chat_input[0].set_value("Je suis perdu").run()
    assert not (tmp_path / "memoire" / "etat.json").exists()
    assert "autre onglet" in " ".join(w.value for w in autre.warning)


def test_la_situation_n_est_pas_gardee(page, tmp_path, monkeypatch):
    garder(page).set_value(True).run()
    monkeypatch.setattr(FauxOllama, "reponse", {"destination": "verifier_aide"})
    page.chat_input[0].set_value("Je gagne 1437 euros net, ai-je droit à la prime d'activité ?").run()
    assert not page.exception and "1437" in " ".join(m.value for c in page.chat_message for m in c.markdown)
    assert "1437" not in (tmp_path / "memoire" / "etat.json").read_text(encoding="utf-8")
