"""Règles d'analyse d'un CV : tout est calculé ici, sans LLM.

- `comparer` : une exigence de l'annonce est-elle écrite dans le CV ? Sur quelle ligne ?
- `conseils` : ce qui manque dans la présentation, au regard de quelques règles simples.
"""
import re
from typing import Literal

from pydantic import BaseModel

from premierpas.connaissances.recherche import _MOTS_VIDES
from premierpas.guardrails import normaliser

Statut = Literal["present", "a_verifier", "non_trouve"]

# Mots d'annonce qui ne disent pas quelle compétence est demandée.
_GENERIQUES = set(
    "maitrise maitriser connaissance connaissances connaitre experience experiences bon bonne bonnes tres "
    "excellent excellente solide solides capacite capacites niveau notion notions pratique outil outils "
    "logiciel logiciels sens esprit aisance competence competences idealement souhaite souhaitee apprecie "
    "appreciee type minimum formation diplome utilisation savoir".split()
)
_NIVEAUX = {  # sur le texte d'origine : « BUT » est un diplôme, « but » non
    2: r"\b(?:BTS|DUT|DEUST)\b",
    3: r"\b(?:[Ll]icence|LICENCE|[Bb]achelor|BACHELOR|BUT)\b",
    5: r"\b(?:[Mm]ast[eè]re?|MASTER|[Ii]ng[ée]nieure?|MBA)\b",
    8: r"\b(?:[Dd]octorat|DOCTORAT|PhD)\b",
}


class Exigence(BaseModel):
    texte: str             # mots exacts de l'annonce
    souhaite: bool = False  # « serait un plus »
    statut: Statut = "non_trouve"
    preuve: str | None = None  # ligne du CV


_MOT = r"[a-z0-9][a-z0-9+#]*(?:\.[a-z0-9]+)*"  # garde « c++ », « c# » et « node.js » entiers


def mots_cles(texte: str) -> list[str]:
    trouves = re.findall(_MOT, normaliser(texte))
    utiles = [m for m in trouves if m not in _MOTS_VIDES and (len(m) > 1 or m in ("c", "r"))]
    return [m for m in utiles if m not in _GENERIQUES]


def meme_mot(a: str, b: str) -> bool:
    """« analyses » et « analyse » oui ; « java » et « javascript » non."""
    if a == b:
        return True
    commun = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return commun >= 4 and commun >= max(len(a), len(b)) - 2


def niveau(texte: str) -> int | None:
    """Plus haut niveau d'études écrit, en années après le bac."""
    trouves = [int(n) for n in re.findall(r"\bbac\s*\+\s*([2-8])\b", texte, re.I)]
    trouves += [n for n, motif in _NIVEAUX.items() if re.search(motif, texte)]
    return max(trouves, default=None)


def comparer(texte: str, lignes: list[str]) -> tuple[Statut, str | None]:
    """« present » : tous les mots sur une même ligne. « a_verifier » : une partie seulement."""
    if re.search(r"\d\s*(?:a \d\s*)?ans?\b", normaliser(texte)):
        return "a_verifier", None  # une durée d'expérience se discute, elle ne se cherche pas
    demandes = [int(n) for n in re.findall(r"\bbac\s*\+\s*([2-8])\b", texte, re.I)]
    if minimum := (min(demandes) if demandes else niveau(texte)):
        ligne = max(lignes, key=lambda l: niveau(l) or 0, default="")
        return ("present", ligne) if (niveau(ligne) or 0) >= minimum else ("non_trouve", None)
    cles = mots_cles(texte)
    if not cles:
        return "a_verifier", None
    # Un mot à majuscule est souvent un nom d'outil : « Tableau » n'est pas « tableaux ».
    noms = {normaliser(m) for m in re.findall(r"\b[A-ZÀ-Ý]\w*", texte)}

    def trouve(cle: str, ligne: str) -> bool:
        return any(cle == m or (cle not in noms and meme_mot(cle, m)) for m in re.findall(_MOT, normaliser(ligne)))

    scores = [(sum(trouve(c, l) for c in cles), l) for l in lignes]
    meilleur, ligne = max(scores, key=lambda s: s[0], default=(0, ""))
    if meilleur == len(cles):
        return "present", ligne
    return ("a_verifier", ligne) if meilleur * 2 >= len(cles) else ("non_trouve", None)


_RUBRIQUES = {
    "tes expériences (stages, alternance et projets compris)": r"experience|parcours professionnel|stage|alternance|projet",
    "ta formation": r"formation|diplome|etudes|scolarite",
    "tes compétences": r"competence|savoir-faire|outils|logiciels|informatique",
    "tes langues": r"langue|anglais|espagnol|allemand",
}
_DATE = r"\b(?:19|20)\d{2}\b|\b\d{1,2}/\d{2,4}\b"
_VERBE = r"\b(?:realis|cre|develop|gest|ger|anim|organis|analys|concev|concept|redig|redact|accueil|vent|suivi|mis|particip|pilot|coordonn|prepar|charge|respons)\w*"


def conseils(texte: str, retires: list[str], metier: str) -> list[str]:
    """Conseils par ordre d'importance. Chacun découle d'une observation dans le CV."""
    lignes = texte.split("\n")
    normalise = normaliser(texte)
    c = []
    if absents := [n for n, t in (("ton e-mail", "email"), ("ton téléphone", "telephone")) if t not in retires]:
        c.append(f"Je n'ai pas trouvé {' ni '.join(absents)} : un recruteur doit pouvoir te joindre.")
    if absentes := [nom for nom, motif in _RUBRIQUES.items() if not re.search(motif, normalise)]:
        c.append(f"Je n'ai pas repéré {', ni '.join(absentes)}. Si tu as de quoi remplir, ajoute-le.")
    entete = normaliser(" ".join(lignes[:6]))
    if not all(any(meme_mot(m, e) for e in re.findall(r"[a-z0-9+#]+", entete)) for m in mots_cles(metier)):
        c.append(f"Écris le métier visé (« {metier} ») en haut du CV : on doit le comprendre en quelques secondes.")
    actions = [l for l in lignes if len(l.split()) >= 4 and re.search(_VERBE, normaliser(l))]
    if actions and not any(re.search(r"\d", re.sub(_DATE, "", l)) for l in actions):
        c.append(f"Aucune de tes missions n'a de chiffre. Par exemple, pour « {actions[0]} » : combien, à quelle "
                 "fréquence, avec quel résultat ? N'indique que des chiffres exacts.")
    if "naissance" in retires:
        c.append("Ta date de naissance n'est pas nécessaire : tu peux la retirer.")
    nombre = len(texte.split())
    if nombre > 700:
        c.append(f"Ton CV compte environ {nombre} mots. Pour un premier emploi, vise une page.")
    elif nombre < 100:
        c.append(f"Ton CV est très court (environ {nombre} mots) : détaille tes missions, projets et outils.")
    return c
