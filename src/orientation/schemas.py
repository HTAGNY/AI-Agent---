"""Schémas de données partagés par tout l'agent."""
from typing import Literal, Optional

from pydantic import BaseModel, Field

NiveauEtudes = Literal[
    "terminale_generale", "terminale_techno", "terminale_pro",
    "bac+1", "bac+2", "bac+3", "bac+4", "bac+5",
]
Domaine = Literal[
    "informatique", "ingenierie", "droit", "commerce", "gestion", "rh",
    "finance", "sante", "psychologie", "communication", "sciences", "sport",
    "agriculture", "environnement", "education", "arts", "langues", "tourisme", "social", "architecture"
]


class ProfilEtudiant(BaseModel):
    """Ce que l'agent sait de l'étudiant. None = pas encore communiqué."""
    niveau: Optional[NiveauEtudes] = None
    formation_actuelle: Optional[str] = Field(default=None, max_length=120)
    specialites: list[str] = Field(default_factory=list)
    moyenne: Optional[float] = Field(default=None, ge=0, le=20)
    region: Optional[str] = Field(default=None, max_length=60)
    centres_interet: list[Domaine] = Field(default_factory=list)
    mobilite: Optional[bool] = None

    def champs_manquants(self) -> list[str]:
        manquants = []
        if self.niveau is None:
            manquants.append("niveau")
        if not self.centres_interet:
            manquants.append("centres_interet")
        return manquants

    def fusionner(self, nouveau: "ProfilEtudiant") -> "ProfilEtudiant":
        """Les nouvelles infos complètent l'ancien profil sans rien effacer."""
        data = self.model_dump()
        for cle, valeur in nouveau.model_dump().items():
            if valeur in (None, []):
                continue
            if isinstance(valeur, list):
                data[cle] = list(dict.fromkeys(data[cle] + valeur))
            else:
                data[cle] = valeur
        return ProfilEtudiant(**data)


# ---- Données du catalogue -------------------------------------------------
class Formation(BaseModel):
    id: str
    nom: str
    type: str
    niveau_entree: Literal["bac", "bac+2", "bac+3"]
    domaine: Domaine
    ville: str
    region: str
    alternance: bool
    source_url: str
    source_type: Optional[str] = None
    verification_requise: bool = True


class Metier(BaseModel):
    id: str
    nom: str
    domaine: Domaine
    description: str
    competences: list[str]
    source_url: str
    source_type: Optional[str] = None
    verification_requise: bool = True


class Passage(BaseModel):
    """Un extrait de fiche d'aide officielle retrouvé par la recherche."""
    titre: str
    organisme: str
    url: str
    verifie_le: str
    texte: str
    score: float


# ---- Entrées des tools (validées avant exécution) -------------------------
class RechercheFormations(BaseModel):
    domaine: Domaine
    session: Optional[str] = None
    region: Optional[str] = None
    niveau_entree: Optional[Literal["bac", "bac+2", "bac+3"]] = None
    alternance: Optional[bool] = None
    limite: int = Field(default=3, ge=1, le=5)


class RechercheTexte(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    limite: int = Field(default=3, ge=1, le=5)
    domaine: Optional[Literal["aides", "formations", "metiers", "general"]] = "general"

class EnregistrerFavoris(BaseModel):
    session: str = Field(min_length=1, max_length=60)
    formation_ids: list[str] = Field(min_length=1, max_length=10)


# ---- Décisions du LLM et résultats ------------------------------------------
class Analyse(BaseModel):
    """Sortie de l'UNIQUE appel LLM de compréhension : skill + infos de profil."""
    skill: Literal["formations", "metiers", "aides", "suivi", "parcours", "discussion", "hors_sujet"]
    profil: ProfilEtudiant


class ResultatSkill(BaseModel):
    statut: Literal["reponse", "clarification", "abstention", "erreur", "approbation"]
    texte: str
    sources: list[str] = Field(default_factory=list)
    ids: list[str] = Field(default_factory=list)      # formations proposées (pour le suivi)
    action: Optional[dict] = None   