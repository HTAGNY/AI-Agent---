"""Profil de l'utilisateur : ce que l'agent sait, et ce qu'il doit demander.

Règle de minimisation : un champ n'existe que s'il change une réponse. Les
revenus et le logement n'y figurent pas : `verifier_aide` les demande au
moment du calcul, sans les conserver.

L'idée d'une fusion qui n'efface rien vient de
`nextstep/agent/profile_manager.py`.
"""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from premierpas.contrats import SkillName

Parcours = Literal["classique", "apprentissage", "professionnalisation"]
Souhait = Literal["rester", "partir", "etudes"]

# « 2027-09 » : on dit « je finis en septembre », rarement un jour précis.
# Un type `date` obligerait l'agent à inventer ce jour.
Mois = Annotated[str, Field(pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")]
TexteCourt = Annotated[str, Field(max_length=100)]


class Profil(BaseModel):
    """`None` signifie toujours « je ne sais pas encore »."""

    model_config = ConfigDict(
        extra="forbid",             # un champ inconnu (ex. numéro de sécu) est refusé
        frozen=True,                # on ne modifie pas un profil, on en crée un nouveau
        str_strip_whitespace=True,
    )

    parcours: Parcours | None = None
    niveau_diplome: int | None = Field(default=None, ge=0, le=8)  # bac+N
    date_diplome: Mois | None = None
    date_fin_alternance: Mois | None = None
    souhait: Souhait | None = None
    metier_vise: TexteCourt | None = None
    ville: TexteCourt | None = None
    age: int | None = Field(default=None, ge=15, le=99)

    @field_validator("*", mode="before")
    @classmethod
    def _vide_devient_inconnu(cls, valeur: object) -> object:
        """Un champ de formulaire laissé vide n'est pas une information."""
        if isinstance(valeur, str) and not valeur.strip():
            return None
        return valeur

    @model_validator(mode="after")
    def _verifier_coherence(self) -> "Profil":
        if self.parcours == "classique" and self.date_fin_alternance is not None:
            raise ValueError("Un parcours classique n'a pas de date de fin d'alternance.")
        return self

    @property
    def est_alternant(self) -> bool:
        return self.parcours in ("apprentissage", "professionnalisation")


def fusionner(ancien: Profil, nouveau: Profil) -> Profil:
    """Ajoute les nouvelles informations sans effacer les anciennes."""
    donnees = ancien.model_dump() | nouveau.model_dump(exclude_none=True)
    # L'utilisateur corrige son parcours : la date d'alternance n'a plus de sens.
    if nouveau.parcours == "classique" and nouveau.date_fin_alternance is None:
        donnees["date_fin_alternance"] = None
    return Profil(**donnees)


QUESTIONS: dict[str, str] = {
    "parcours": "As-tu suivi une formation classique, un apprentissage ou un contrat de professionnalisation ?",
    "date_diplome": "Quand as-tu obtenu, ou quand vas-tu obtenir, ton diplôme (mois et année) ?",
    "date_fin_alternance": "Quand ton contrat d'alternance se termine-t-il (mois et année) ?",
    "souhait": "Souhaites-tu rester dans ton entreprise, chercher ailleurs ou poursuivre tes études ?",
    "metier_vise": "Quel métier vises-tu ?",
    "ville": "Dans quelle ville cherches-tu ?",
    "age": "Quel âge as-tu ? Certaines aides ont une limite d'âge.",
}


def champs_manquants(skill: SkillName, profil: Profil) -> list[str]:
    """Champs indispensables à la skill et encore inconnus, par ordre de priorité."""
    requis: dict[SkillName, list[str]] = {
        "info_demarche": [],        # une question générale ne demande aucun profil
        "verifier_aide": [],        # la skill demande elle-même ce que l'aide exige
        "explorer_emploi": ["metier_vise", "ville"],
        "analyser_cv": ["metier_vise"],
        "plan_action": ["parcours"],
    }
    champs = requis[skill]
    # La suite du plan dépend du parcours : on ne parle pas d'alternance à tous.
    if skill == "plan_action" and profil.est_alternant:
        champs += ["date_fin_alternance", "souhait"]
    elif skill == "plan_action" and profil.parcours == "classique":
        champs += ["date_diplome"]
    return [champ for champ in champs if getattr(profil, champ) is None]


def prochaine_question(skill: SkillName, profil: Profil) -> str | None:
    """Une seule question à la fois ; `None` si la skill peut démarrer."""
    manquants = champs_manquants(skill, profil)
    return QUESTIONS[manquants[0]] if manquants else None
