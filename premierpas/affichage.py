"""Préparation de l'affichage, sans dépendre de Streamlit : tout est testable seul."""
import re
import tempfile
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from premierpas.aides.situation import QUESTIONS_AIDE
from premierpas.contrats import Attente
from premierpas.guardrails import masquer
from premierpas.profil import Profil
from premierpas.routeur import lire_champ

EXEMPLES = {
    "Comprendre une démarche": "Comment s'inscrire à France Travail après ses études ?",
    "Vérifier une aide": "Est-ce que je peux toucher la prime d'activité ?",
    "Explorer les offres": "Ça recrute pour un data analyst à Lyon ?",
    "Faire relire mon CV": "Peux-tu relire mon CV ?",
    "Savoir quoi faire": "Mon contrat d'apprentissage se termine bientôt, par quoi commencer ?",
}
NE_SAIT_PAS = "Je ne sais pas"
_CHOIX = {
    "parcours": ["Formation classique", "Apprentissage", "Contrat de professionnalisation", NE_SAIT_PAS],
    "souhait": ["Rester dans mon entreprise", "Chercher ailleurs", "Poursuivre mes études", NE_SAIT_PAS],
    "statut": ["En alternance", "Étudiant ou stagiaire", "Salarié", "Sans emploi"],
    "aide": ["Allocation chômage", "Prime d'activité", "Contrat d'engagement jeune", "Mobili-Jeune", "APL"],
    "export": ["Oui, enregistrer", "Non"],
    "annonce": ["Non, sans annonce"],
}


def reponses_rapides(attente: Attente | None) -> list[str]:
    """Boutons proposés pour la question en cours ; vide s'il faut écrire la réponse."""
    if attente is None:
        return []
    if attente.champ == "commune":
        return [c["departement"] for c in attente.faits["candidats"]]
    if attente.champ in _CHOIX:
        return _CHOIX[attente.champ]
    if "(oui / non)" in QUESTIONS_AIDE.get(attente.champ, ""):
        return ["Oui", "Non", NE_SAIT_PAS]
    return []


def en_markdown(texte: str) -> str:
    """Neutralise la mise en forme venue du texte, et garde listes, retraits et liens.

    Une annonce ou une offre est un texte extérieur : sans cela, elle pourrait
    faire charger une image distante ou déguiser un lien.
    """
    # Une ligne vide ferme la liste : sinon la phrase suivante entre dans le dernier élément.
    texte = re.sub(r"(?m)^((?:\d+\.|-| ) .*)\n(?=[^\s\d-])", r"\1\n\n", texte)
    morceaux = re.split(r"(https?://[^\s<>\"»)\]]+)", texte)
    for i, morceau in enumerate(morceaux):
        morceaux[i] = f"<{morceau}>" if i % 2 else re.sub(r"([\\`*_{}\[\]<>#|~$!:])", r"\\\1", morceau)
    # Deux espaces en fin de ligne : retour à la ligne en Markdown.
    return "".join(morceaux).replace("\n", "  \n")


def message_visible(message: str, attente: Attente | None) -> str:
    """Ce qui reste à l'écran : ni CV entier, ni donnée sensible."""
    if attente and attente.champ in ("cv", "annonce") and ("\n" in message or len(message) >= 200):
        return "(texte du CV envoyé)" if attente.champ == "cv" else "(texte de l'annonce envoyé)"
    return masquer(message)


def avec_fichier_temporaire(nom: str, octets: bytes, action) -> Any:
    """L'outil lit un chemin : le fichier déposé existe le temps de l'action, puis il est supprimé."""
    with tempfile.TemporaryDirectory() as dossier:
        # Seule l'extension vient de l'extérieur : le nom d'origine n'est pas repris.
        chemin = Path(dossier) / f"document{Path(nom).suffix.lower()}"
        chemin.write_bytes(octets)
        return action(str(chemin))


def construire_profil(saisie: dict[str, Any]) -> tuple[Profil | None, str]:
    """Profil issu du formulaire, ou None et le message à afficher."""
    donnees = dict(saisie)
    for champ, nom in (("date_diplome", "du diplôme"), ("date_fin_alternance", "de fin d'alternance")):
        if texte := (donnees.get(champ) or "").strip():
            donnees[champ] = lire_champ(champ, texte)
            if donnees[champ] is None:
                return None, f"Écris la date {nom} avec le mois et l'année, par exemple « septembre 2027 »."
    try:
        return Profil(**donnees), ""
    except ValidationError as erreur:
        if any(not e["loc"] for e in erreur.errors()):
            return None, "Un parcours classique n'a pas de date de fin d'alternance."
        return None, "À corriger : " + ", ".join(str(e["loc"][0]).replace("_", " ") for e in erreur.errors()) + "."


def resumer_trace(evenements: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Une ligne lisible par événement du journal."""
    lignes = []
    for e in evenements:
        details = dict(e["details"])
        nom = f"outil : {details.pop('outil')}" if e["evenement"] == "outil" else e["evenement"]
        resultat = details.pop("statut", None) or details.pop("destination", "")
        reste = ", ".join(f"{c} = {v}" for c, v in details.items() if v not in (None, [], {}, ""))
        lignes.append({"Étape": e["etape"], "Événement": nom, "Résultat": resultat, "Détails": reste})
    return lignes
