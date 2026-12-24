
import re
from typing import Optional

from orientation.knowledge.catalogue import normaliser
from orientation.llm.client import rediger_depuis_sources
from orientation.schemas import ResultatSkill
from orientation.skills.base import Contexte, Skill


NIVEAU_VERS_ENTREE = {
    "bac+2": "bac+2",
    "bac+3": "bac+3",
    "bac+4": "bac+3",
    "bac+5": "bac+3",
}

# Questions générales sur les diplômes.
DIPLOMES = (
    r"\b(but|bts|licence|master|cpge|prepa|bachelor|"
    r"ecole d.ingenieurs?|dut|deust|pass|las)\b"
)

QUESTION_GENERALE = (
    r"\b(difference|differences|c.est quoi|qu.est.ce|"
    r"comment (fonctionne|marche)|comparer|ou bien|plutot)\b"
)

# Parcours réglementés ou soumis à des modalités d'accès spécifiques.
PARCOURS_REGLEMENTES = (
    r"\b(kinesitherapie|kinesitherapeute|medecine|"
    r"infirmier|infirmiere|orthophoniste|ergotherapeute|"
    r"maieutique|sage femme|pharmacie)\b"
)

FICHE_DU_DIPLOME = {
    "but": "but",
    "dut": "but",
    "bts": "bts",
    "licence": "licence",
    "master": "master",
    "cpge": "classes preparatoires",
    "prepa": "classes preparatoires",
    "ecole d ingenieurs": "ingenieur",
    "ecole d ingenieur": "ingenieur",
    "pass": "sante",
    "las": "sante",
}

SCORE_MIN_REPERES = 0.3


def diplomes_cites(message: str) -> list[str]:
    m = normaliser(message).replace("'", " ")

    return list(
        dict.fromkeys(
            FICHE_DU_DIPLOME[d]
            for d in FICHE_DU_DIPLOME
            if re.search(rf"\b{d}\b", m)
        )
    )


def question_generale_sur_les_diplomes(message: str) -> bool:
    m = normaliser(message)

    return bool(
        re.search(QUESTION_GENERALE, m)
        and re.search(DIPLOMES, m)
    )


def question_generale_parcours_reglemente(message: str) -> bool:
    m = normaliser(message)

    return bool(re.search(PARCOURS_REGLEMENTES, m))


class SkillFormations(Skill):
    nom = "formations"
    outils_autorises = ["rechercher_formations", "rechercher_aides"]

    def precondition(self, ctx: Contexte) -> Optional[str]:

        # Une question générale sur un diplôme ne nécessite pas
        # de connaître le profil de l'étudiant.
        if question_generale_sur_les_diplomes(ctx.message):
            return None

        # Même principe pour les questions générales sur les
        # parcours réglementés, par exemple la kinésithérapie.
        if question_generale_parcours_reglemente(ctx.message):
            return None

        if not ctx.profil.centres_interet:
            return (
                "Quel domaine t'intéresse ? "
                "(informatique, droit, santé, commerce, RH...)"
            )

        if ctx.profil.niveau is None:
            return "Tu es en quelle classe ou année d'études actuellement ?"

        return None

    def executer(self, ctx: Contexte) -> ResultatSkill:

        # Traitement des questions générales sur les diplômes.
        if question_generale_sur_les_diplomes(ctx.message):
            return self._expliquer_diplomes(ctx)

        # Traitement spécifique des parcours réglementés.
        if question_generale_parcours_reglemente(ctx.message):
            return self._expliquer_parcours_reglemente(ctx)

        p = ctx.profil
        pref = ctx.preferences or {}

        entree = NIVEAU_VERS_ENTREE.get(p.niveau, "bac")
        message_norm = normaliser(ctx.message)

        # Les demandes orientées données sont une spécialisation
        # de l'informatique.
        axe_donnees = any(
            x in message_norm
            for x in (
                "data",
                "donnee",
                "statistique",
                "intelligence artificielle",
                "machine learning",
                "business intelligence",
                "bi ",
            )
        )

        domaine = (
            "informatique"
            if axe_donnees and "informatique" in p.centres_interet
            else p.centres_interet[0]
        )

        formations = ctx.appeler_outil(
            "rechercher_formations",
            {
                "domaine": domaine,
                "region": p.region,
                "niveau_entree": entree,
                "session": ctx.session,
            },
        )

        # Le filtre de région reste strict, mais un diplôme national (licence,
        # DE infirmier...) existe aussi hors des villes du catalogue : on complète
        # les résultats locaux au lieu de répondre « rien trouvé ».
        if p.region and len(formations) < 3:
            nationales = ctx.appeler_outil(
                "rechercher_formations",
                {
                    "domaine": domaine,
                    "region": "National",
                    "niveau_entree": entree,
                    "session": ctx.session,
                },
            )
            deja = {f.id for f in formations}
            formations = (
                formations + [f for f in nationales if f.id not in deja]
            )[:3]

        if axe_donnees:
            mots_data = (
                "data",
                "donnee",
                "statistique",
                "intelligence artificielle",
                "machine learning",
                "business intelligence",
                "analytique",
            )

            formations = [
                f for f in formations
                if any(
                    t in normaliser(f.nom + " " + f.domaine)
                    for t in mots_data
                )
            ]

        passages = ctx.appeler_outil(
            "rechercher_aides",
            {
                "question": ctx.message,
                "domaine": "formations",
                "limite": 3,
            },
        )

        passages = [
            p for p in passages
            if p.score >= SCORE_MIN_REPERES
        ]

        if not formations:
            localisation = f" en {p.region}" if p.region else ""
            axe = (
                " dans le domaine des données"
                if axe_donnees
                else " dans le domaine demandé"
            )

            return ResultatSkill(
                statut="abstention",
                texte=(
                    f"Je n'ai pas encore de formation suffisamment "
                    f"documentée correspondant à ton niveau"
                    f"{localisation}{axe}. "
                    "Je préfère ne pas te proposer une formation "
                    "hors de tes critères. "
                    "Je peux néanmoins comparer les parcours possibles "
                    "à partir de sources officielles."
                ),
            )

        elements = []

        for f in formations:
            elements.append(
                f"FORMATION : {f.nom}\n"
                f"Type : {f.type}\n"
                f"Domaine : {f.domaine}\n"
                f"Ville : {f.ville}\n"
                f"Région : {f.region}\n"
                + (
                    "Portée : diplôme national, aucun établissement précis "
                    "vérifié dans la région de l'étudiant\n"
                    if f.region == "National" else ""
                )
                + f"Niveau d'entrée catalogue : {f.niveau_entree}\n"
                f"Alternance indiquée : "
                f"{'oui' if f.alternance else 'non'}\n"
                f"Source : {f.source_url}\n"
                f"Statut : {f.source_type or 'non précisé'} ; "
                f"vérification établissement/campagne requise : "
                f"{f.verification_requise}"
            )

        for p in passages:
            elements.append(
                f"REPÈRE DOCUMENTAIRE : {p.titre}\n"
                f"Organisme : {p.organisme}\n"
                f"Vérifié le : {p.verifie_le}\n"
                f"Contenu : {p.texte}"
            )

        consignes = (
            "Réponds directement à la question de l'étudiant. "
            "Présente les pistes retrouvées et explique leur pertinence "
            "au regard de son niveau et de son domaine. "
            "Compare les options si plusieurs existent. "
            "Signale les informations absentes (prérequis détaillés, "
            "admission, calendrier, frais, alternance) au lieu de les inventer. "
            "Ne présente jamais un enregistrement indicatif comme une place "
            "ouverte ou une admission garantie. "
            "Termine par une question de suivi utile, sans redemander "
            "une information déjà connue. "
            "N'affiche ni URL ni bibliographie dans le corps."
        )

        contexte_question = (
            f"{ctx.message}\n"
            f"Profil connu : {ctx.profil.model_dump_json()}"
        )

        texte = rediger_depuis_sources(
            contexte_question,
            consignes + "\n\nDONNÉES RETROUVÉES :\n"
            + "\n\n".join(elements),
            ctx.trace,
        )

        if not texte:
            texte = (
                "Voici les pistes présentes dans le catalogue local :\n"
                + "\n".join(
                    f"- **{f.nom}** ({f.type}), "
                    f"{f.ville} ({f.region}). "
                    f"Niveau d'entrée catalogue : {f.niveau_entree}. "
                    f"Alternance indiquée : "
                    f"{'oui' if f.alternance else 'non'}. "
                    "Vérifie les conditions auprès de l'établissement."
                    for f in formations
                )
            )

            if passages:
                texte += (
                    "\n\nRepères complémentaires :\n"
                    + "\n".join(p.texte for p in passages)
                )

        if formations:
            texte += "\n\nTu veux que je les enregistre dans ton suivi ?"

        sources = {f.source_url for f in formations}
        sources.update(p.url for p in passages if p.url)

        return ResultatSkill(
            statut="reponse",
            texte=texte,
            sources=sorted(sources),
            ids=[f.id for f in formations],
            action=(
                {
                    "outil": "enregistrer_favoris",
                    "args": {
                        "session": ctx.session,
                        "formation_ids": [f.id for f in formations],
                    },
                }
                if formations
                else None
            ),
        )

    def _expliquer_diplomes(self, ctx: Contexte) -> ResultatSkill:
        """Recherche une fiche documentaire par diplôme cité."""

        ctx.trace.append(
            {
                "type": "decision",
                "nom": "question_generale_diplomes",
                "diplomes": diplomes_cites(ctx.message),
            }
        )

        retenus = []

        for diplome in diplomes_cites(ctx.message):
            candidats = ctx.appeler_outil(
                "rechercher_aides",
                {
                    "question": diplome,
                    "domaine": "formations",
                    "limite": 5,
                },
            )

            fiche = next(
                (
                    p for p in candidats
                    if diplome in normaliser(p.titre)
                ),
                None,
            )

            if fiche:
                retenus.append(fiche)

        if not retenus:
            return ResultatSkill(
                statut="abstention",
                texte=(
                    "Je n'ai pas de fiche fiable sur ces diplômes. "
                    "Tu trouveras leur description sur onisep.fr."
                ),
            )

        texte = (
            "Voici ce que disent les fiches officielles :\n\n"
            + "\n\n".join(
                f"**{p.titre}** : {p.texte}"
                for p in retenus
            )
        )

        return ResultatSkill(
            statut="reponse",
            texte=texte,
            sources=sorted({p.url for p in retenus if p.url}),
        )

    def _expliquer_parcours_reglemente(
        self,
        ctx: Contexte,
    ) -> ResultatSkill:
        """
        Recherche des informations documentaires sur les parcours
        réglementés sans exiger au préalable le niveau de l'étudiant.
        """

        ctx.trace.append(
            {
                "type": "decision",
                "nom": "question_generale_parcours_reglemente",
            }
        )

        # La recherche lexicale doit aussi retrouver une fiche quand la formulation
        # de l'étudiant diffère légèrement du titre du document (ex. « infirmière »).
        termes_cibles = {
            "infirmier": "diplome etat infirmier IFSI formation soins infirmiers admission",
            "infirmiere": "diplome etat infirmier IFSI formation soins infirmiers admission",
            "kinesitherapie": "formation masseur kinesitherapeute IFMK admission etudes sante",
            "kinesitherapeute": "formation masseur kinesitherapeute IFMK admission etudes sante",
            "medecine": "etudes medecine PASS LAS admission universite",
            "orthophoniste": "formation certificat capacite orthophoniste admission",
            "ergotherapeute": "diplome etat ergotherapeute formation admission",
            "sage femme": "maieutique sage femme etudes admission diplome",
            "pharmacie": "etudes pharmacie PASS LAS admission diplome",
        }
        message_norm = normaliser(ctx.message)
        requete_documentaire = ctx.message
        for terme, requete in termes_cibles.items():
            if terme in message_norm:
                requete_documentaire += " " + requete
                break

        passages = ctx.appeler_outil(
            "rechercher_aides",
            {
                "question": requete_documentaire,
                "domaine": "formations",
                "limite": 5,
            },
        )

        # Seuil plus souple pour les questions de parcours réglementés : la
        # requête contient souvent des mots de contexte absents du titre officiel.
        passages = [p for p in passages if p.score >= 0.10]

        if not passages:
            return ResultatSkill(
                statut="abstention",
                texte=(
                    "Je n'ai pas encore de documentation suffisamment "
                    "fiable dans mon catalogue pour détailler ce parcours. "
                    "Pour connaître les voies d'accès et les conditions "
                    "officielles, je te recommande de consulter les fiches "
                    "de l'Onisep et les informations du ministère chargé "
                    "de l'enseignement supérieur."
                ),
            )

        elements = [
            (
                f"SOURCE : {p.titre}\n"
                f"Organisme : {p.organisme}\n"
                f"Contenu : {p.texte}\n"
                f"URL : {p.url}"
            )
            for p in passages
        ]

        consignes = (
            "Réponds à la question sur le parcours réglementé en France "
            "uniquement à partir des informations documentaires fournies. "
            "Présente les principales étapes d'accès et les diplômes "
            "mentionnés dans les sources. "
            "N'invente aucun prérequis, aucune durée et aucune garantie "
            "d'admission. "
            "Précise lorsque les conditions peuvent dépendre de la "
            "formation ou de l'établissement. "
            "Si les sources sont insuffisantes, indique clairement "
            "les informations qui restent à vérifier."
        )

        texte = rediger_depuis_sources(
            ctx.message,
            consignes + "\n\nDOCUMENTATION RETROUVÉE :\n"
            + "\n\n".join(elements),
            ctx.trace,
        )

        if not texte:
            texte = (
                "Voici les informations disponibles dans la documentation :\n\n"
                + "\n\n".join(
                    f"**{p.titre}** : {p.texte}"
                    for p in passages
                )
            )

        sources = sorted({p.url for p in passages if p.url})

        return ResultatSkill(
            statut="reponse",
            texte=texte,
            sources=sources,
        )
