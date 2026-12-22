"""Catalogue des étapes possibles d'un plan d'action.

Chaque étape a une date calculée depuis la fin de l'alternance ou le diplôme,
et la section de fiche qui la justifie. Sans fiche, elle est présentée comme
un conseil. Les tests vérifient que chaque détail est appuyé par sa fiche.
"""
from collections.abc import Callable
from dataclasses import dataclass

from premierpas.profil import Profil


@dataclass(frozen=True)
class Etape:
    id: str
    titre: str
    detail: str
    decalage: int                          # en mois, par rapport à la date de référence
    concerne: Callable[[Profil], bool]
    fiche: tuple[str, str] | None = None   # (fiche, section) ; None : simple conseil


# Un souhait inconnu garde les deux voies ouvertes : rester ou partir.
def _peut_rester(p: Profil) -> bool:
    return p.est_alternant and p.souhait in ("rester", None)


def _cherche(p: Profil) -> bool:
    return p.souhait != "etudes"


def _apprenti(p: Profil) -> bool:
    return p.parcours == "apprentissage"


CATALOGUE: tuple[Etape, ...] = (
    Etape("candidater_etudes", "Repère les formations et leurs dates de candidature",
          "Les dates varient selon les écoles : vérifie-les sur leur site.", -8, lambda p: p.souhait == "etudes"),
    Etape("parler_employeur", "Demande à ton employeur s'il peut te garder",
          "Demande quel contrat, quel poste et quelle date. Une réponse tôt te laisse le temps de chercher ailleurs.",
          -5, _peut_rester),
    Etape("cibler", "Choisis le métier, le secteur et le contrat que tu vises",
          "Clarifie le métier, le secteur et le type de contrat visés, puis lis les compétences demandées dans les offres.",
          -4, _cherche, ("premier_emploi", "Préparer sa recherche")),
    Etape("cv", "Prépare ton CV et ta lettre",
          "Adapte le CV à chaque poste avec les mots-clés de l'offre, et mets en valeur tes stages et projets d'études.",
          -4, _cherche, ("premier_emploi", "CV et lettre")),
    Etape("candidater", "Commence à candidater",
          "Combine offres publiées, candidatures spontanées, salons de recrutement et réseau professionnel.",
          -3, _cherche, ("premier_emploi", "Où chercher")),
    Etape("contrat_apprenti", "Si ton entreprise te garde, relis le contrat proposé",
          "Aucune période d'essai ne peut être imposée, sauf si la convention collective prévoit le contraire. "
          "La durée de l'apprentissage compte pour l'ancienneté.",
          -1, lambda p: _peut_rester(p) and _apprenti(p), ("fin_apprentissage", "Rester dans l'entreprise après l'apprentissage")),
    Etape("contrat_pro", "Si ton entreprise te garde, relis le contrat proposé",
          "Un CDI n'a pas de date de fin prévue. Vérifie le poste, le salaire et la période d'essai.",
          -1, lambda p: _peut_rester(p) and not _apprenti(p)),
    Etape("documents", "Si tu quittes l'entreprise, récupère tes documents",
          "L'employeur doit remettre un certificat de travail, une attestation France Travail et un solde de tout compte.",
          0, _apprenti, ("fin_apprentissage", "Documents à recevoir si tu quittes l'entreprise")),
    Etape("documents_pro", "Garde tes documents de fin de contrat",
          "Selon ta situation, l'attestation employeur et les derniers bulletins de salaire sont demandés pour "
          "s'inscrire à France Travail.",
          0, lambda p: p.parcours == "professionnalisation" and _cherche(p),
          ("inscription_france_travail", "Documents à préparer")),
    Etape("france_travail", "Si tu es sans emploi, inscris-toi à France Travail",
          "L'inscription se fait en ligne sur francetravail.fr. Elle est aussi possible dans une agence.",
          0, _cherche, ("inscription_france_travail", "Comment s'inscrire")),
    Etape("chomage", "Vérifie ton droit au chômage",
          "La fin de ton contrat peut ouvrir droit aux allocations chômage, sous conditions. "
          "Demande-moi « ai-je droit au chômage ? » pour les vérifier.",
          0, lambda p: p.est_alternant and _cherche(p), ("chomage_alternance", "Apprentis et contrats de professionnalisation")),
    Etape("cej", "Si ta recherche est difficile, regarde le contrat d'engagement jeune",
          "Le CEJ s'adresse aux jeunes de 16 à 25 ans qui ont du mal à trouver un emploi durable, "
          "avec un accompagnement par France Travail ou une Mission Locale.",
          2, lambda p: _cherche(p) and (p.age is None or p.age <= 25), ("contrat_engagement_jeune", "Public et accompagnement")),
    Etape("aide_demarches", "Fais-toi aider si une démarche te bloque",
          "Les espaces France Services aident gratuitement à faire ses démarches administratives.",
          0, lambda p: p.souhait == "etudes", ("france_services", "Se faire aider gratuitement")),
)
DELAI_INSCRIPTION_CHOMAGE = 12  # mois après la fin du contrat (allocation_chomage, « Inscription et délai »)
