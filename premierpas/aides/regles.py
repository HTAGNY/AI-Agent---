"""Conditions officielles des aides, une par une.

Un test renvoie :
- True ou False : condition remplie ou non ;
- le nom d'un champ : cette information manque ;
- None : seul l'organisme peut trancher.
Un changement de montant se fait ici, sans toucher au reste du code.
"""
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, get_args

from premierpas.aides.situation import Situation

AideId = Literal["allocation_chomage", "prime_activite", "contrat_engagement_jeune", "mobili_jeune", "aide_logement"]
AIDES: tuple[AideId, ...] = get_args(AideId)

SEUIL_PRIME_ETUDIANT = 1162.80    # F33375, page à jour au 1er décembre 2026
PLAFOND_MOBILI_JEUNE = 2276.82    # F33173, page à jour au 1er décembre 2026

Test = Callable[[Situation], bool | str | None]


@dataclass(frozen=True)
class Condition:
    libelle: str
    test: Test


@dataclass(frozen=True)
class Aide:
    id: AideId
    nom: str
    conditions: tuple[Condition, ...]
    a_savoir: str
    demarche: str
    organisation: str
    url: str
    consulte_le: str = "2026-12-22"


def _champ(nom: str) -> Test:
    """Condition oui/non lue directement dans la situation."""
    def test(s: Situation) -> bool | str:
        valeur = getattr(s, nom)
        return nom if valeur is None else valeur
    return test


def _age(test: Callable[[int], bool | None]) -> Test:
    return lambda s: "age" if s.age is None else test(s.age)


def _statut(oui: set[str], a_voir: set[str] = frozenset()) -> Test:
    def test(s: Situation) -> bool | str | None:
        if s.statut is None:
            return "statut"
        return None if s.statut in a_voir else s.statut in oui
    return test


def _duree_chomage(s: Situation) -> bool | str:
    if s.mois_travailles is None:
        return "mois_travailles"
    if s.mois_travailles == 5:  # suffisant seulement pour une première demande
        return "jamais_indemnise" if s.jamais_indemnise is None else s.jamais_indemnise
    return s.mois_travailles >= 6


def _revenu_prime(s: Situation) -> bool | str:
    if s.statut is None:
        return "statut"
    if s.revenu_net is None:
        return "revenu_net"
    if s.revenu_net == 0:
        return False
    if s.statut not in ("alternant", "etudiant") or s.revenu_net > SEUIL_PRIME_ETUDIANT:
        return True
    return "parent_isole" if s.parent_isole is None else s.parent_isole


def _selon_organisme(_: Situation) -> None:
    return None


SP = "Service-Public.fr (DILA)"
URL = "https://www.service-public.gouv.fr/particuliers/vosdroits/"

REGLES: dict[AideId, Aide] = {a.id: a for a in (
    Aide("allocation_chomage", "l'allocation chômage (ARE)", (
        Condition("perdre son emploi sans avoir démissionné", _champ("fin_involontaire")),
        Condition("avoir travaillé 6 mois sur les 24 derniers, ou 5 mois pour une première demande", _duree_chomage),
        Condition("s'inscrire à France Travail dans les 12 mois après la fin du contrat", _champ("fin_recente")),
        Condition("avoir moins de 55 ans (d'autres règles s'appliquent ensuite)", _age(lambda a: True if a < 55 else None)),
    ), "Certaines démissions sont reconnues comme légitimes. Il faut aussi résider en France et chercher activement un emploi.",
        "inscris-toi sur francetravail.fr dès le lendemain de la fin de ton contrat.", SP, URL + "F38881"),
    Aide("prime_activite", "la prime d'activité", (
        Condition("avoir au moins 18 ans", _age(lambda a: a >= 18)),
        Condition("travailler et, pour un étudiant ou un alternant, gagner plus de 1 162,80 € par mois "
                  "(sauf parent seul avec enfant)", _revenu_prime),
        Condition("avoir des revenus modestes pour ton foyer", _selon_organisme),
    ), "La gratification de stage ne compte pas comme un revenu. Des conditions de séjour s'ajoutent si tu n'es pas français.",
        "fais la simulation puis la demande sur le site de la Caf (ou de la MSA).", SP, URL + "F33375"),
    Aide("contrat_engagement_jeune", "le contrat d'engagement jeune (CEJ)", (
        Condition("avoir de 16 à 25 ans, ou jusqu'à 29 ans avec une reconnaissance de travailleur handicapé",
                  _age(lambda a: True if 16 <= a <= 25 else None if 26 <= a <= 29 else False)),
        Condition("n'être ni étudiant, ni en formation, et être sans emploi", _statut({"sans_emploi"}, {"salarie"})),
        Condition("avoir des difficultés à trouver un emploi durable", _selon_organisme),
    ), "Ta situation compte au moment de la demande : après une alternance ou des études, refais le point.",
        "contacte ta mission locale ou France Travail.", SP, URL + "F32700"),
    Aide("mobili_jeune", "l'aide Mobili-Jeune", (
        Condition("être en apprentissage ou en contrat de professionnalisation", _statut({"alternant"})),
        Condition("avoir moins de 30 ans", _age(lambda a: a < 30)),
        Condition("travailler dans une entreprise privée non agricole", _champ("entreprise_privee")),
        Condition("gagner au plus 2 276,82 € brut par mois", lambda s: "salaire_brut" if s.salaire_brut is None
                  else s.salaire_brut <= PLAFOND_MOBILI_JEUNE),
        Condition("avoir choisi son logement pour se rapprocher de l'école ou de l'entreprise", _champ("logement_rapproche")),
        Condition("loger à plus de 70 km ou 40 minutes de l'ancienne adresse, ou payer deux loyers", _champ("logement_eloigne")),
        Condition("faire la demande entre 3 mois avant et 5 mois après le début du contrat ou sa date anniversaire",
                  _champ("delai_mobili")),
    ), "Il ne faut pas avoir déjà un dossier Mobili-Jeune en cours.",
        "fais la demande auprès d'Action Logement.", SP, URL + "F33173"),
    Aide("aide_logement", "l'aide au logement (APL)", (
        Condition("être locataire, colocataire ou sous-locataire déclaré", _champ("locataire")),
        Condition("y habiter à titre principal, au moins 8 mois par an", _champ("residence_principale")),
        Condition("ne pas avoir de lien de parenté avec son propriétaire", lambda s: "proprietaire_hors_famille"
                  if s.proprietaire_hors_famille is None else s.proprietaire_hors_famille or None),
        Condition("avoir des ressources et un logement qui respectent les critères de la Caf", _selon_organisme),
    ), "En alternance, regarde aussi l'aide Mobili-Jeune. Un titre de séjour valide est demandé aux étrangers.",
        "fais la simulation puis la demande sur le site de la Caf (ou de la MSA).", SP, URL + "F12006"),
)}
