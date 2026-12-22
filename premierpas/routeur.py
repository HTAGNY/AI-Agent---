"""Routeur : transforme une phrase en décision (skill + informations de profil).

Principe : le LLM propose, le code contrôle.
1. Une donnée sensible ou une demande d'agir à la place de la personne
   arrête tout, avant l'appel au LLM.
2. Le LLM propose une destination et des informations, au format JSON imposé.
3. Pydantic valide la destination ; deux essais au maximum.
4. Le code corrige les erreurs de destination reconnaissables sans ambiguïté.
5. Chaque information est gardée seulement si le message la justifie.
6. Si le LLM échoue, l'utilisateur choisit lui-même dans un menu.
"""
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from premierpas.aides.situation import ne_sait_pas
from premierpas.contrats import SKILLS, SkillName
from premierpas.guardrails import contient_donnee_sensible, demande_d_agir, normaliser
from premierpas.llm import ClientLLM, ErreurLLM
from premierpas.profil import Profil, fusionner, prochaine_question
from premierpas.skills.verifier_aide import cite_une_aide

MAX_ESSAIS = 2
LONGUEUR_MAX = 2000

DestinationLLM = SkillName | Literal["hors_perimetre", "a_clarifier"]
Destination = DestinationLLM | Literal["donnee_sensible"]

MENU = (
    "Que souhaites-tu faire ?\n"
    "1. Comprendre une démarche ou un droit\n"
    "2. Vérifier si une aide te concerne\n"
    "3. Explorer les offres d'emploi\n"
    "4. Faire relire ton CV\n"
    "5. Savoir par quoi commencer"
)
HORS_PERIMETRE = (
    "Je ne peux pas t'aider sur ce sujet. J'accompagne les jeunes diplômés vers leur "
    "premier emploi : démarches, aides, offres, CV et plan d'action."
)
REFUS_AGIR = (
    "Je ne peux pas postuler, envoyer ou signer à ta place. Je peux en revanche t'aider à "
    "préparer ta candidature ou ta démarche."
)
DONNEE_SENSIBLE = (
    "Ton message semble contenir une donnée sensible (numéro de sécurité sociale, IBAN ou "
    "mot de passe). Je ne l'ai pas traité : reformule-le sans cette information."
)


class PropositionLLM(BaseModel):
    """Format imposé au LLM. Volontairement souple : le contrôle vient ensuite."""

    model_config = ConfigDict(extra="forbid")

    destination: DestinationLLM
    parcours: Literal["classique", "apprentissage", "professionnalisation"] | None
    niveau_diplome: int | None
    date_diplome: str | None
    date_fin_alternance: str | None
    souhait: Literal["rester", "partir", "etudes"] | None
    metier_vise: str | None
    ville: str | None
    age: int | None


class Decision(BaseModel):
    """Résultat du routeur, seul objet que le reste de l'agent utilisera."""

    destination: Destination
    profil: Profil
    message_agent: str | None = None  # question ou refus ; None si la skill peut démarrer
    origine: Literal["regle", "llm", "secours"]
    alertes: list[str] = []           # ce qui a été rejeté, pour les traces


CONSIGNE = """Tu es le routeur d'un assistant qui aide les jeunes diplômés en France à trouver leur premier emploi.
Tu ne réponds pas à la question : tu choisis une destination et tu relèves les informations écrites dans le message.

DESTINATIONS
- info_demarche : question générale sur une démarche, un droit, un contrat, une aide ou un organisme (où s'inscrire, à qui s'adresser).
- verifier_aide : la personne demande si ELLE a droit à une aide, dans SA situation.
- explorer_emploi : chercher des offres, un poste, ou savoir si un métier ou une ville recrute.
- analyser_cv : relire, améliorer ou adapter un CV ou une candidature.
- plan_action : la personne raconte sa situation et demande quoi faire, par où commencer, ou se dit perdue.
- hors_perimetre : sans rapport avec le premier emploi ; litige avec un employeur ; titre de séjour ; création d'entreprise ; demande d'agir à sa place (postuler, envoyer, s'inscrire pour elle).
- a_clarifier : salutation, ou message trop court ou trop vague pour choisir.

INFORMATIONS
Mets null si l'information n'est pas écrite dans le message. Ne devine jamais.
Dates au format AAAA-MM. metier_vise et ville : recopie les mots du message.

EXEMPLES
"Comment fonctionne la période d'essai ?" -> info_demarche
"Avec mes revenus, est-ce que je peux toucher l'APL ?" -> verifier_aide
"Ça recrute dans la logistique à Lille ?" -> explorer_emploi, ville "Lille"
"Mon contrat de professionnalisation se termine en juin 2027, et après ?" -> plan_action, parcours "professionnalisation", date_fin_alternance "2027-06"
"À quel organisme s'adresser quand on est sans emploi ?" -> info_demarche
"Envoie ma candidature à cette entreprise" -> hors_perimetre
"Écris-moi un poème" -> hors_perimetre
"Salut !" -> a_clarifier
"""


# --- 4. Corriger la destination ----------------------------------------------

_RELIRE_CV = re.compile(
    r"\b(?:compar|reli[srt]|relire|corrig|amelior|adapt|analys|optimis)\w*\b.{0,60}\b(?:cv|curriculum)\b"
    r"|\b(?:cv|curriculum)\b.{0,60}\b(?:compar|relire|corrig|amelior|adapt|analys|optimis|correspond)")
# Une aide citée à la première personne : « le CEJ, je peux l'avoir ? »
_POUR_MOI = re.compile(r"\b(?:je|moi|me|mon|ma|mes)\b|\b[jm]'")
_EXPLIQUER = re.compile(r"\b(?:comment|combien|quand|quels?|quelles?|c'est quoi|qu'est-ce|expliqu\w*|compren\w*|fonctionn\w*)\b")
_REGLE_CONTRAT = re.compile(r"\b(?:peut|peuvent|doit|doivent|faut|droit|oblig\w*|impos\w*|legal\w*)\b")
_OFFRES = re.compile(r"\boffres?\b|\brecrut|\bcherche|\btrouve")
_DOMAINE = re.compile(
    r"\bcd[id]\b|contrat (?:de travail|d'apprentissage|pro\b|de professionnalisation)|periode d'essai|france travail"
    r"|pole emploi|\bchomage\b|\binterim\b|temps partiel|premier emploi|certificat de travail|solde de tout compte")
_HORS_DOMAINE = re.compile(
    r"litige|tribunal|prud'?hom|avocat|plainte|harcel|porter plainte|titre de sejour|\bvisa\b|auto-?entrepr"
    r"|micro-?entrepr|(?:creer|monter|lancer) (?:mon|ma|une) (?:entreprise|boite|societe)|impaye|ne (?:me )?paie pas")
_ORDRE = re.compile(r"\b(?:envoie|envoyer|postule|signe|redige|ecris|appelle|contacte)(?:-|\b)")
_QUESTION = re.compile(r"\?|^(?:comment|combien|quel|quand|est-ce|faut-il|pourquoi|qui|ou)\b")


def corriger_destination(destination: DestinationLLM, message: str) -> DestinationLLM:
    """Le LLM rejette parfois une demande qui est dans notre sujet.

    Corrections volontairement étroites. Une erreur reste sans danger : `info_demarche`
    s'abstient sans fiche, et les autres skills commencent par poser une question.
    """
    texte = normaliser(message)
    if destination == "explorer_emploi":  # une règle de contrat n'est pas une recherche d'offres
        regle = _DOMAINE.search(texte) and _REGLE_CONTRAT.search(texte) and _QUESTION.search(texte)
        return "info_demarche" if regle and not _OFFRES.search(texte) else destination
    if destination not in ("hors_perimetre", "a_clarifier", "info_demarche"):
        return destination
    if _HORS_DOMAINE.search(texte) or _ORDRE.search(texte):
        return destination
    if _RELIRE_CV.search(texte) and not re.match(r"comment\b", texte):
        return "analyser_cv"
    if cite_une_aide(message) and _POUR_MOI.search(texte) and not _EXPLIQUER.search(texte):
        return "verifier_aide"
    if destination == "hors_perimetre" and (_DOMAINE.search(texte) or cite_une_aide(message)) and _QUESTION.search(texte):
        return "info_demarche"
    return destination


# --- 5. Chaque information doit être justifiée par le message ----------------

_MOIS = ["janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet", "aout",
         "septembre", "octobre", "novembre", "decembre"]

_INDICES = {
    ("parcours", "apprentissage"): r"\bapprenti",
    ("parcours", "professionnalisation"): r"professionnalisation|\bcontrat pro\b",
    ("parcours", "classique"): r"classique|formation initiale|(?:sans|pas d'|pas fait d')\s*(?:alternance|apprentissage)",
    ("souhait", "rester"): r"(?<!pas )(?<!plus )(?<!pas envie de )(?<!plus envie de )\brest(?:er|e)\b(?! pas| plus)|(?:pas|plus) (?:envie de )?(?:quitter|partir)\b|\bembauch|(?<!pas )(?<!plus )\bgarde(?! pas| plus)",
    ("souhait", "partir"): r"(?<!pas )(?<!plus )(?<!pas envie de )(?<!plus envie de )\b(?:partir|quitter)\b|(?:pas|plus) (?:envie de )?(?:y )?rester\b|\breste (?:pas|plus)\b"
                             r"|\bquitt(?:e|erai) (?:mon |cette |ma |l'|la )(?:entreprise|employeur|boite|societe)|\bailleurs\b|autre entreprise|(?:pas|plus) garde\b|\bgarde (?:pas|plus)\b",
    ("souhait", "etudes"): r"\betudes\b|\bpoursui|\breprendre\b",
    ("niveau_diplome", 2): r"\bbts\b|\bdut\b",
    ("niveau_diplome", 3): r"\blicence\b|\bbachelor\b|\bbut\b",
    ("niveau_diplome", 5): r"\bmaster\b|\bingenieur|\bmastere\b",
    ("niveau_diplome", 8): r"\bdoctorat\b|\bthese\b",
}


def _est_justifie(champ: str, valeur: str | int, texte: str) -> bool:
    if champ == "age":
        return re.search(rf"\b{valeur}\s*ans\b", texte) is not None
    if champ in ("ville", "metier_vise"):
        return re.search(rf"\b{re.escape(normaliser(str(valeur)))}\b", texte) is not None
    if champ in ("date_diplome", "date_fin_alternance"):
        annee, _, mois = str(valeur).partition("-")
        if not mois.isdigit() or not 1 <= int(mois) <= 12:
            return False
        mois_ecrit = _MOIS[int(mois) - 1] in texte or f"{mois}/{annee}" in texte
        return annee in texte and mois_ecrit
    if champ == "niveau_diplome" and re.search(rf"\bbac\s*\+\s*{valeur}\b", texte):
        return True
    indice = _INDICES.get((champ, valeur))
    return indice is not None and re.search(indice, texte) is not None


def extraire_profil(proposition: PropositionLLM, message: str) -> tuple[Profil, list[str]]:
    """Garde les informations prouvées et valides ; signale les autres."""
    texte = normaliser(message)
    profil, alertes = Profil(), []
    for champ, valeur in proposition.model_dump(exclude={"destination"}, exclude_none=True).items():
        if valeur == "":
            continue
        if not _est_justifie(champ, valeur, texte):
            alertes.append(f"{champ}={valeur!r} rejeté : absent du message")
            continue
        try:
            profil = fusionner(profil, Profil(**{champ: valeur}))
        except ValidationError:
            alertes.append(f"{champ}={valeur!r} rejeté : valeur invalide")
    return profil, alertes


def lire_texte_court(message: str) -> str | None:
    """Métier ou ville donnés en réponse : « à Lyon », « Je vise data analyst »."""
    if ne_sait_pas(message):
        return None
    texte = re.sub(r"^\s*(?:je (?:vise|cherche|veux être)|plutôt|sur|à|a|dans|vers|comme|un|une)\s+", "",
                   message.strip(" .!\n"), flags=re.I)
    texte = re.sub(r"^\s*(?:un |une )?(?:poste|emploi|métier) d(?:e |')", "", texte, flags=re.I).strip()
    valide = 2 <= len(texte) <= 60 and len(texte.split()) <= 6 and "?" not in texte and re.search(r"[^\W\d_]{2}", texte)
    return texte if valide else None


def lire_champ(champ: str, message: str) -> str | None:
    """Lit la réponse à une question du profil (« en septembre 2027 », « ailleurs »...)."""
    if champ in ("metier_vise", "ville"):
        return lire_texte_court(message)
    texte = normaliser(message)
    if champ in ("date_diplome", "date_fin_alternance"):
        annee = re.findall(r"\b20\d{2}\b", texte)
        mois = [i for i, nom in enumerate(_MOIS, 1) if re.search(rf"\b{nom}\b", texte)]
        mois = mois or [int(m) for m in re.findall(r"\b(0?[1-9]|1[0-2])[/-]20\d{2}\b", texte)]
        return f"{annee[0]}-{mois[0]:02}" if len(annee) == len(mois) == 1 else None
    trouves = [valeur for (c, valeur), motif in _INDICES.items() if c == champ and re.search(motif, texte)]
    return trouves[0] if len(trouves) == 1 else None


def completer_profil(profil: Profil, message: str) -> Profil:
    """Pour un plan, relève ce qui est écrit clairement mais que le LLM a oublié.

    Mêmes règles que pour lire une réponse : deux lectures possibles, donc rien.
    """
    for champ in ("parcours", "souhait"):
        if getattr(profil, champ) is None and (valeur := lire_champ(champ, message)):
            profil = fusionner(profil, Profil(**{champ: valeur}))
    champ = "date_fin_alternance" if profil.est_alternant else "date_diplome"
    if profil.parcours and getattr(profil, champ) is None and (valeur := lire_champ(champ, message)):
        profil = fusionner(profil, Profil(**{champ: valeur}))
    return profil


# --- Fonction principale ----------------------------------------------------

def router(message: str, client: ClientLLM, profil: Profil = Profil()) -> Decision:
    message = message.strip()
    if not message:
        return Decision(destination="a_clarifier", profil=profil, message_agent=MENU, origine="regle")
    if len(message) > LONGUEUR_MAX:
        return Decision(destination="a_clarifier", profil=profil, origine="regle",
                        message_agent=f"Ton message dépasse {LONGUEUR_MAX} caractères : résume ta demande.")
    if contient_donnee_sensible(message):
        return Decision(destination="donnee_sensible", profil=profil,
                        message_agent=DONNEE_SENSIBLE, origine="regle")
    if demande_d_agir(message):
        return Decision(destination="hors_perimetre", profil=profil,
                        message_agent=REFUS_AGIR, origine="regle")

    alertes: list[str] = []
    for essai in range(1, MAX_ESSAIS + 1):
        try:
            brut = client.generer_json(CONSIGNE, message, PropositionLLM.model_json_schema())
            proposition = PropositionLLM.model_validate_json(brut)
            break
        except (ErreurLLM, ValidationError) as erreur:
            alertes.append(f"essai {essai} : {type(erreur).__name__}")
    else:  # aucun essai n'a réussi
        return Decision(destination="a_clarifier", profil=profil, message_agent=MENU,
                        origine="secours", alertes=alertes)

    nouveau, rejets = extraire_profil(proposition, message)
    alertes += rejets
    destination = corriger_destination(proposition.destination, message)
    if destination != proposition.destination:
        alertes.append(f"destination corrigée : {proposition.destination} -> {destination}")
    try:
        profil = fusionner(profil, nouveau)
    except ValidationError:
        alertes.append("profil contradictoire : nouvelles informations ignorées")

    if destination == "plan_action":
        profil = completer_profil(profil, message)
    if destination in SKILLS:
        message_agent = prochaine_question(destination, profil)
    else:
        message_agent = HORS_PERIMETRE if destination == "hors_perimetre" else MENU
    return Decision(destination=destination, profil=profil, message_agent=message_agent,
                    origine="llm", alertes=alertes)
