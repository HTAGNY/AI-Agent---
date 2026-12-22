"""Situation de la personne : questions à poser et lecture de ses réponses.

Ces informations servent au calcul, puis disparaissent : elles ne rejoignent
pas le profil (sauf l'âge) et n'apparaissent pas dans les traces.
"""
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from premierpas.guardrails import normaliser

Statut = Literal["alternant", "etudiant", "salarie", "sans_emploi"]
Montant = float | None


class Situation(BaseModel):
    """`None` signifie « pas encore demandé »."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    age: int | None = Field(default=None, ge=15, le=99)
    statut: Statut | None = None
    revenu_net: Montant = Field(default=None, ge=0, le=50_000)
    parent_isole: bool | None = None
    fin_involontaire: bool | None = None
    fin_recente: bool | None = None
    mois_travailles: int | None = Field(default=None, ge=0, le=24)
    jamais_indemnise: bool | None = None
    entreprise_privee: bool | None = None
    salaire_brut: Montant = Field(default=None, ge=0, le=50_000)
    logement_rapproche: bool | None = None
    logement_eloigne: bool | None = None
    delai_mobili: bool | None = None
    locataire: bool | None = None
    residence_principale: bool | None = None
    proprietaire_hors_famille: bool | None = None


# Les questions oui/non sont tournées pour que « oui » soit la réponse favorable.
QUESTIONS_AIDE: dict[str, str] = {
    "age": "Quel âge as-tu ?",
    "statut": "Quelle est ta situation aujourd'hui : en alternance, étudiant ou stagiaire, salarié, ou sans emploi ?",
    "revenu_net": "Combien gagnes-tu en moyenne par mois avec ton travail ? Indique le montant net social de ta fiche de paie (0 si tu ne travailles pas).",
    "parent_isole": "Élèves-tu seul(e) un ou plusieurs enfants ? (oui / non)",
    "fin_involontaire": "Ton contrat se termine-t-il sans démission de ta part : fin de CDD ou d'alternance, licenciement, rupture conventionnelle ? (oui / non)",
    "fin_recente": "Ce contrat est-il encore en cours, ou terminé depuis moins de 12 mois ? (oui / non)",
    "mois_travailles": "Sur les 24 mois avant la fin de ce contrat, combien de mois as-tu travaillé comme salarié ? Compte l'alternance, mais pas les stages.",
    "jamais_indemnise": "Est-ce la première fois que tu demandes l'allocation chômage ? (oui / non)",
    "entreprise_privee": "Ton entreprise est-elle du secteur privé, hors agriculture ? (oui / non)",
    "salaire_brut": "Quel est ton salaire mensuel brut, en euros ?",
    "logement_rapproche": "As-tu choisi ton logement pour te rapprocher de ton école ou de ton entreprise ? (oui / non)",
    "logement_eloigne": "Ton logement est-il à plus de 70 km ou de 40 minutes de ton ancienne adresse, ou paies-tu deux loyers ? (oui / non)",
    "delai_mobili": "Ton contrat a-t-il commencé, ou passé sa date anniversaire, il y a moins de 5 mois, ou est-ce prévu dans les 3 prochains mois ? (oui / non)",
    "locataire": "Es-tu locataire, colocataire ou sous-locataire déclaré ? (oui / non)",
    "residence_principale": "Est-ce ta résidence principale, occupée au moins 8 mois par an ? (oui / non)",
    "proprietaire_hors_famille": "Ton propriétaire est-il extérieur à ta famille ? (oui / non)",
}

_STATUTS: dict[Statut, str] = {
    "alternant": r"alternan|apprenti|professionnalisation",
    "etudiant": r"etudiant|stagiaire|en stage|\betudes\b",
    "sans_emploi": r"sans emploi|chomage|recherche d'emploi|cherche (?:un |du )?(?:emploi|travail)|sans travail",
    "salarie": r"salarie|\bcdi\b|\bcdd\b|interim",
}
_NOMBRE = r"\d{1,3}(?:[ \u00a0\u202f]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?"


def ne_sait_pas(message: str) -> bool:
    return re.search(r"\b(?:sais pas|sais plus|aucune idee|pas sure?)\b", normaliser(message)) is not None


def _nombre(texte: str) -> float:
    return float(re.sub(r"\s", "", texte).replace(",", "."))


def lire_reponse(champ: str, message: str) -> bool | int | float | str | None:
    """Lit une réponse courte. Dans le doute, renvoie None : la question est reposée."""
    texte = normaliser(message).strip()
    if champ == "statut":
        if re.search(r"\b(?:pas|plus|ni)\b", texte):
            return None  # « je ne suis plus étudiant » ne dit pas la situation actuelle
        trouves = [s for s, motif in _STATUTS.items() if re.search(motif, texte)]
        return trouves[0] if len(trouves) == 1 else None
    if champ in ("revenu_net", "salaire_brut", "age", "mois_travailles"):
        if champ != "age" and re.fullmatch(r"(?:zero|rien|aucun|0)\W*", texte):
            return 0
        if champ == "mois_travailles":
            texte = re.sub(r"\bun an\b", "1 an", texte).replace("deux ans", "2 ans")
            ans, mois = re.search(r"(\d+) ?ans?\b", texte), re.search(r"(\d+) ?mois", texte)
            if ans:  # plafonné à la période de 24 mois sur laquelle porte la question
                return min(24, 12 * int(ans[1]) + (int(mois[1]) if mois else 0))
        nombres = re.findall(_NOMBRE, texte)
        # « 25 k€ », « 25 000 par an » : ce n'est pas un montant mensuel.
        if len(nombres) != 1 or re.search(r"\d ?k\b|\bk€|par an\b|annuel", texte):
            return None
        valeur = _nombre(nombres[0])
        if champ in ("age", "mois_travailles"):
            return min(24, int(valeur)) if champ == "mois_travailles" else int(valeur)
        return valeur
    debut = re.match(r"(oui|non)\b", texte)
    return None if debut is None else debut[1] == "oui"


def lire_message(message: str) -> dict[str, float | int]:
    """Relève dans la demande ce qui y est écrit sans ambiguïté."""
    texte, faits = normaliser(message), {}
    revenu = re.search(rf"\b(?:gagne|salaire|touche|revenus?)\b[^.\d]{{0,25}}({_NOMBRE}) ?(?:€|euros?)([^.]{{0,20}})", texte)
    if revenu and not re.search(r"par an\b|annuel", revenu[2]):
        champ = "salaire_brut" if "brut" in revenu[2] else "revenu_net" if "net" in revenu[2] else None
        if champ:  # ni « net » ni « brut » : on posera la question
            faits[champ] = _nombre(revenu[1])
    if mois := re.search(r"\btravaille (?:pendant )?(\d+) mois\b", texte):
        faits["mois_travailles"] = min(24, int(mois[1]))
    return faits
