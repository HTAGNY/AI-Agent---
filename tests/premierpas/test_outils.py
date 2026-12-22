import json

import pytest
from pydantic import BaseModel, Field

from premierpas.guardrails import masquer
from premierpas.outils.echeance import CALCULER_ECHEANCE
from premierpas.outils.executeur import ErreurTemporaire, Executeur, Outil, RegistreOutils
from premierpas.traces import Journal


class Entree(BaseModel):
    texte: str = Field(min_length=1)
    revenu: int = 0


class Sortie(BaseModel):
    longueur: int


class Fonction:
    """Joue une suite de résultats ou d'erreurs et compte ses exécutions."""

    def __init__(self, *resultats):
        self.resultats, self.executions = list(resultats), 0

    def __call__(self, entree):
        self.executions += 1
        resultat = self.resultats.pop(0) if self.resultats else {"longueur": len(entree.texte)}
        if isinstance(resultat, Exception):
            raise resultat
        return resultat


@pytest.fixture
def journal(tmp_path):
    return Journal(tmp_path / "traces.jsonl")


def lire(journal):
    return [json.loads(l) for l in journal.fichier.read_text(encoding="utf-8").splitlines()]


def creer(journal, fonction=None, skill="plan_action", approbations=(), **options):
    outil = Outil("essai", Entree, Sortie, fonction or Fonction(), frozenset({"plan_action"}), **options)
    return Executeur(RegistreOutils([outil]), skill, journal, approbations)


def test_appel_reussi(journal):
    r = creer(journal).executer("essai", {"texte": "abc"})
    assert (r.ok, r.donnees, r.essais) == (True, {"longueur": 3}, 1)


@pytest.mark.parametrize("nom, skill, donnees, statut", [
    ("inexistant", "plan_action", {"texte": "a"}, "outil_inconnu"),
    ("essai", "analyser_cv", {"texte": "a"}, "non_autorise"),
    ("essai", "plan_action", {"texte": ""}, "entree_invalide"),
    ("essai", "plan_action", {}, "entree_invalide"),
])
def test_refus_sans_execution(journal, nom, skill, donnees, statut):
    f = Fonction()
    assert creer(journal, f, skill).executer(nom, donnees).statut == statut
    assert f.executions == 0


def test_budget_par_demande(journal):
    f = Fonction()
    ex = creer(journal, f)
    statuts = [ex.executer("essai", {"texte": "a"}).statut for _ in range(6)]
    assert statuts == ["ok"] * 5 + ["budget_epuise"]
    assert f.executions == 5
    assert creer(journal).executer("essai", {"texte": "a"}).ok  # nouvelle demande, nouveau budget


def test_les_appels_refuses_comptent_dans_le_budget(journal):
    ex = creer(journal)
    for _ in range(5):
        ex.executer("inexistant", {})
    assert ex.executer("essai", {"texte": "a"}).statut == "budget_epuise"


def test_erreur_temporaire_puis_succes(journal):
    r = creer(journal, Fonction(ErreurTemporaire())).executer("essai", {"texte": "a"})
    assert (r.ok, r.essais) == (True, 2)


def test_erreur_temporaire_repetee(journal):
    f = Fonction(ErreurTemporaire(), ErreurTemporaire(), ErreurTemporaire())
    r = creer(journal, f).executer("essai", {"texte": "a"})
    assert (r.statut, f.executions) == ("echec", 2)


def test_bug_non_relance_et_message_interne_cache(journal):
    f = Fonction(KeyError("chemin/secret"))
    r = creer(journal, f).executer("essai", {"texte": "a"})
    assert (r.statut, f.executions) == ("echec", 1)
    assert "secret" not in r.erreur


def test_sortie_invalide_refusee(journal):
    r = creer(journal, Fonction({"longueur": "beaucoup"})).executer("essai", {"texte": "a"})
    assert (r.statut, r.donnees) == ("sortie_invalide", {})


def test_approbation_liee_aux_donnees_et_a_usage_unique(journal):
    f = Fonction()
    demande = creer(journal, f, approbation=True).executer("essai", {"texte": "abc"})
    assert demande.statut == "approbation_requise" and f.executions == 0

    ex = creer(journal, f, approbations=[demande.demande_id], approbation=True)
    assert ex.executer("essai", {"texte": "autre"}).statut == "approbation_requise"
    assert ex.executer("essai", {"texte": "abc"}).ok
    assert ex.executer("essai", {"texte": "abc"}).statut == "approbation_requise"
    assert f.executions == 1


def test_action_approuvee_jamais_relancee(journal):
    f = Fonction(ErreurTemporaire())
    demande = creer(journal, f, approbation=True).executer("essai", {"texte": "a"})
    r = creer(journal, f, approbations=[demande.demande_id], approbation=True).executer("essai", {"texte": "a"})
    assert (r.statut, f.executions) == ("echec", 1)


def test_traces_reliees_et_sans_donnee_privee(journal):
    ex = creer(journal, champs_prives=frozenset({"revenu"}))
    ex.executer("essai", {"texte": "mon numéro : 2 99 05 75 123 456 78", "revenu": 1500})
    ex.executer("essai", {"texte": "a", "revenu": "mille"})
    lignes = lire(journal)
    assert [l["etape"] for l in lignes] == [1, 2]
    assert {l["trace_id"] for l in lignes} == {journal.trace_id}
    brut = journal.fichier.read_text(encoding="utf-8")
    assert "123 456" not in brut and "1500" not in brut and "mille" not in brut


def test_masquer_garde_le_reste_du_texte():
    assert masquer("IBAN FR76 3000 6000 0112 3456 7890 189, merci") == "IBAN [masqué], merci"
    assert masquer("J'ai 23 ans, né en 2003") == "J'ai 23 ans, né en 2003"


@pytest.mark.parametrize("cible, attendu", [
    ("2027-09", {"mois_restants": 9, "situation": "a_venir"}),
    ("2026-12", {"mois_restants": 0, "situation": "ce_mois"}),
    ("2026-10", {"mois_restants": -2, "situation": "passee"}),
])
def test_calculer_echeance(journal, cible, attendu):
    ex = Executeur(RegistreOutils([CALCULER_ECHEANCE]), "plan_action", journal)
    assert ex.executer("calculer_echeance", {"date_cible": cible, "aujourd_hui": "2026-12"}).donnees == attendu


def test_nom_en_double_refuse():
    outil = Outil("essai", Entree, Sortie, Fonction(), frozenset())
    with pytest.raises(ValueError):
        RegistreOutils([outil, outil])
