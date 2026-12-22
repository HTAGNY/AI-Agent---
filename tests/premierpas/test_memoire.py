"""Tests de la mémoire : ce qui est gardé, ce qui ne l'est pas, et les pannes."""
import os
from datetime import datetime, timedelta

import pytest

from premierpas.contrats import Attente, Source
from premierpas.memoire import DUREE, NON_GARDE, Echange, Etat, Memoire
from premierpas.profil import Profil

SOURCE = Source(numero=1, titre="t", organisation="o", url="https://a.fr", consulte_le="2026-12-22")


@pytest.fixture
def memoire(tmp_path):
    return Memoire(tmp_path / "m" / "etat.json")


def dire(texte, role="user", **autres):
    return Echange(role=role, texte=texte, **autres)


def test_aller_retour(memoire):
    etat = Etat(profil=Profil(metier_vise="juriste"), plan_donne=True, etapes_faites=["cv"],
                echanges=[dire("bonjour"), dire("réponse", "assistant", sources=[SOURCE], trace=[{"etape": 1}])],
                attente=Attente(skill="plan_action", champ="export", faits={"contenu": "x", "demande_id": "y"}))
    memoire.enregistrer(etat)
    relu, avis = memoire.charger()
    assert avis is None and relu.echanges[1].sources == [SOURCE] and relu.echanges[1].trace == []
    assert (relu.profil, relu.attente, relu.etapes_faites) == (etat.profil, etat.attente, ["cv"])


def test_echanges_prives_et_donnees_sensibles_absents_du_disque(memoire):
    memoire.enregistrer(Etat(
        echanges=[dire("bonjour"), dire("je gagne 1437 €", prive=True), dire("mon avis", "assistant", prive=True),
                  dire("mon IBAN FR76 3000 6000 0112 3456 7890 189")],
        attente=Attente(skill="analyser_cv", champ="annonce", faits={"cv": "stage à la mutuelle", "retires": []})))
    brut = memoire.fichier.read_text(encoding="utf-8")
    assert not any(secret in brut for secret in ("1437", "mon avis", "mutuelle", "3000 6000"))
    etat, _ = memoire.charger()
    assert [e.texte for e in etat.echanges] == ["bonjour", NON_GARDE, "mon IBAN [masqué]"] and etat.attente is None


@pytest.mark.parametrize("contenu", ["", "{", '{"version": 2}', '{"profil": {"age": 7}}', '{"inconnu": 1}'])
def test_fichier_abime_mis_de_cote(memoire, contenu):
    memoire.fichier.parent.mkdir()
    memoire.fichier.write_text(contenu, encoding="utf-8")
    etat, avis = memoire.charger()
    assert etat is None and "abîmée" in avis and not memoire.active
    assert memoire.fichier.with_suffix(".illisible").read_text(encoding="utf-8") == contenu
    memoire.effacer()
    assert not list(memoire.fichier.parent.iterdir())


def test_etat_trop_ancien_supprime(memoire):
    memoire.fichier.parent.mkdir()
    vieux = Etat(enregistre_le=datetime.now() - DUREE - timedelta(days=1))
    memoire.fichier.write_text(vieux.model_dump_json(), encoding="utf-8")
    etat, avis = memoire.charger()
    assert etat is None and "90 jours" in avis and not memoire.active


def test_coupure_pendant_l_ecriture_garde_l_ancien_etat(memoire, monkeypatch):
    memoire.enregistrer(Etat(etapes_faites=["cv"]))
    monkeypatch.setattr(os, "replace", lambda *a: (_ for _ in ()).throw(OSError("coupure")))
    with pytest.raises(OSError):
        memoire.enregistrer(Etat(etapes_faites=[]))
    assert memoire.charger()[0].etapes_faites == ["cv"]
