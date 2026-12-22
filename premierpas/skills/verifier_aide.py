"""Skill `verifier_aide` : « ai-je droit à cette aide ? »

1. Reconnaître l'aide : mots-clés, sinon le LLM choisit dans une liste fermée.
2. L'outil `evaluer_aide` compare la situation aux conditions.
3. S'il manque une information, poser UNE question et attendre.
4. Expliquer le résultat condition par condition. Le LLM n'y participe pas.
"""
import re
from typing import Any, Literal

from pydantic import BaseModel, ValidationError

from premierpas.aides.regles import AIDES, REGLES, AideId
from premierpas.aides.situation import QUESTIONS_AIDE, Situation, lire_message, lire_reponse, ne_sait_pas
from premierpas.contrats import Attente, ReponseSkill, Source
from premierpas.guardrails import normaliser
from premierpas.llm import ClientLLM, ErreurLLM
from premierpas.outils.executeur import Executeur
from premierpas.traces import Journal

_MOTS_CLES: dict[AideId, str] = {
    "allocation_chomage": r"\bchomage\b|\bare\b|\ballocations? (?:de )?retour a l'emploi",
    "prime_activite": r"prime d'activite",
    "contrat_engagement_jeune": r"\bcej\b|engagement jeune",
    "mobili_jeune": r"mobili",
    "aide_logement": r"\bapl\b|\bals\b|\balf\b|\bloyer\b|aides? (?:au|pour le) logement",
}
CHOIX = (
    "Je peux vérifier ces aides avec toi : l'allocation chômage, la prime d'activité, "
    "le contrat d'engagement jeune, l'aide Mobili-Jeune et l'aide au logement (APL). Laquelle t'intéresse ?"
)
PANNE = "Je n'arrive pas à vérifier cette aide pour le moment. Réessaie dans un instant."

CONSIGNE = """Une personne demande si elle a droit à une aide. Choisis l'aide dont elle parle.
- allocation_chomage : revenu après la fin d'un contrat de travail.
- prime_activite : complément pour une personne qui travaille avec un petit salaire.
- contrat_engagement_jeune : accompagnement intensif d'un jeune sans emploi.
- mobili_jeune : loyer d'un alternant.
- aide_logement : loyer de toute personne locataire.
- aucune : autre aide (permis, transport, santé, bourse...) ou aide non précisée.
"""


class ChoixAide(BaseModel):
    aide: AideId | Literal["aucune"]


def cite_une_aide(message: str) -> bool:
    return any(re.search(motif, normaliser(message)) for motif in _MOTS_CLES.values())


def reconnaitre_aide(message: str, client: ClientLLM, journal: Journal) -> AideId | None:
    texte = normaliser(message)
    trouvees = [a for a in AIDES if re.search(_MOTS_CLES[a], texte)]
    if "mobili_jeune" in trouvees and "aide_logement" in trouvees:
        trouvees.remove("aide_logement")  # « Mobili-Jeune pour mon loyer » : la plus précise
    origine = "mots_cles"
    if not trouvees:
        origine = "llm"
        try:
            brut = client.generer_json(CONSIGNE, message, ChoixAide.model_json_schema(), max_tokens=30)
            choix = ChoixAide.model_validate_json(brut).aide
            trouvees = [] if choix == "aucune" else [choix]
        except (ErreurLLM, ValidationError):
            origine = "secours"
    aide = trouvees[0] if len(trouvees) == 1 else None  # deux aides citées : on fait choisir
    journal.noter("aide", aide=aide, origine=origine)
    return aide


def _expliquer(aide_id: AideId, donnees: dict[str, Any]) -> ReponseSkill:
    aide = REGLES[aide_id]
    par_etat: dict[str, list[str]] = {"remplie": [], "non_remplie": [], "a_verifier": []}
    for c in donnees["conditions"]:
        par_etat[c["etat"]].append(c["libelle"])
    if donnees["verdict"] == "non_eligible":
        lignes = [f"D'après tes réponses, tu ne remplis pas toutes les conditions pour {aide.nom} aujourd'hui. [1]"]
    else:
        lignes = [f"Pour {aide.nom}, tu es potentiellement éligible. Seul l'organisme peut le confirmer. [1]"]
    for titre, etat in (("Condition non remplie", "non_remplie"), ("Condition remplie", "remplie"),
                        ("Reste à vérifier", "a_verifier")):
        lignes += [f"- {titre} : {libelle}" for libelle in par_etat[etat]]
    lignes.append(f"À savoir : {aide.a_savoir}")
    if donnees["verdict"] != "non_eligible":
        lignes.append(f"Prochaine étape : {aide.demarche}")
    source = Source(numero=1, titre=aide.nom[0].upper() + aide.nom[1:], organisation=aide.organisation, url=aide.url, consulte_le=aide.consulte_le)
    return ReponseSkill(statut="repondu", texte="\n".join(lignes), sources=[source])


def _evaluer(aide: AideId, faits: dict[str, Any], inconnus: list[str], executeur: Executeur, journal: Journal) -> ReponseSkill:
    resultat = executeur.executer("evaluer_aide", {"aide": aide, "situation": faits, "inconnus": inconnus})
    if not resultat.ok:
        return ReponseSkill(statut="erreur", texte=PANNE)
    champ = resultat.donnees["champ_manquant"]
    journal.noter("evaluation", aide=aide, verdict=resultat.donnees["verdict"], champ_manquant=champ)
    if champ is None:
        return _expliquer(aide, resultat.donnees)
    return ReponseSkill(
        statut="question", texte=f"Pour {REGLES[aide].nom} : {QUESTIONS_AIDE[champ]}",
        attente=Attente(aide=aide, champ=champ, faits=faits, inconnus=inconnus),
    )


def verifier_aide(message: str, age: int | None, executeur: Executeur, client: ClientLLM, journal: Journal) -> ReponseSkill:
    aide = reconnaitre_aide(message, client, journal)
    if aide is None:
        return ReponseSkill(statut="question", texte=CHOIX, attente=Attente(champ="aide"))
    faits: dict[str, Any] = dict(lire_message(message))
    if age is not None:
        faits["age"] = age
    return _evaluer(aide, faits, [], executeur, journal)


def poursuivre(message: str, attente: Attente, age: int | None, executeur: Executeur,
               client: ClientLLM, journal: Journal) -> ReponseSkill | None:
    """Traite la réponse à une question. None : ce n'en était pas une."""
    if attente.aide is None:  # on attendait le nom d'une aide
        if not cite_une_aide(message):
            return None
        return verifier_aide(message, age, executeur, client, journal)
    if ne_sait_pas(message):
        return _evaluer(attente.aide, attente.faits, [*attente.inconnus, attente.champ], executeur, journal)
    valeur = lire_reponse(attente.champ, message)
    if valeur is None:
        return None
    faits = attente.faits | {attente.champ: valeur}
    try:
        Situation(**faits)
    except ValidationError:  # valeur impossible, par exemple 230 ans
        return None
    return _evaluer(attente.aide, faits, attente.inconnus, executeur, journal)
