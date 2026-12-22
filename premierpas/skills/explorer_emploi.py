"""Skill `explorer_emploi` : des pistes d'offres pour un métier et une ville.

1. Identifier la commune ; si deux grandes villes portent ce nom, demander laquelle.
2. Chercher des offres et la tendance du département.
3. Si un service manque, répondre avec le reste : la recherche officielle
   déjà remplie est toujours donnée. Aucune offre n'est écrite par le LLM.
"""
import re
from datetime import date
from typing import Any
from urllib.parse import urlencode

from premierpas.contrats import Attente, ReponseSkill, Source
from premierpas.guardrails import normaliser
from premierpas.outils.emploi import Commune, SortieMarche, SortieOffres
from premierpas.outils.executeur import Executeur
from premierpas.traces import Journal

URL_RECHERCHE = "https://candidat.francetravail.fr/offres/recherche"
URL_JEU_DONNEES = "https://public.opendatasoft.com/explore/dataset/france-travail-offres-emploi-territoires/"


def lien_france_travail(metier: str, commune: Commune | None) -> str:
    return f"{URL_RECHERCHE}?{urlencode({'motsCles': metier} | ({'lieux': commune.code} if commune else {}))}"


def choisir_commune(message: str, candidats: list[dict[str, Any]]) -> dict[str, Any] | None:
    """« 93 », « Seine-Saint-Denis » ou « La Réunion » désignent un seul candidat."""
    texte = normaliser(message)
    par_code = [c for c in candidats if re.search(rf"\b{c['code_departement'].lower()}\b", texte)]
    par_nom = [c for c in candidats if normaliser(c["departement"]) in texte]
    trouves = par_code or par_nom
    return trouves[0] if len(trouves) == 1 else None


def _presenter_offres(o: SortieOffres, metier: str, commune: Commune) -> list[str]:
    if not o.offres:
        return [f"Je n'ai pas trouvé d'offre récente adaptée à un premier emploi pour « {metier} » à {commune.nom}."]
    lignes = ["ATTENTION, démonstration hors ligne : ces offres sont fictives et les autres données ont été enregistrées."] if o.fictif else []
    lignes.append(f"Offres pour « {metier} » vers {commune.nom}" + (" :" if o.fictif else " (source : Adzuna, www.adzuna.fr) :"))
    for i, offre in enumerate(o.offres, 1):
        details = [offre.entreprise, offre.lieu, offre.contrat, offre.publiee_le and f"publiée le {offre.publiee_le}",
                   "débutants bienvenus" if offre.debutant else None]
        lignes.append(f"{i}. {offre.titre} — " + ", ".join(d for d in details if d))
        if offre.url:
            lignes.append(f"   {offre.url}")
    if o.ecartees:
        lignes.append(f"J'ai écarté {o.ecartees} annonce(s) : stage, alternance ou expérience demandée.")
    return lignes


def _presenter_marche(m: SortieMarche, commune: Commune) -> str:
    nombre = f"{m.offres_12_mois:,}".replace(",", " ")
    texte = f"Dans le département ({commune.departement}), {nombre} offres ont été diffusées sur 12 mois, tous métiers confondus"
    if m.part_cdi is not None:
        texte += f", dont {m.part_cdi} % en CDI"
    if m.evolution_annuelle is not None:
        texte += ", évolution sur un an : " + f"{m.evolution_annuelle:+.1f} %".replace(".", ",")
    return f"{texte} (données {m.trimestre}). [2]"


def explorer_emploi(metier: str, ville: str, executeur: Executeur, journal: Journal,
                    commune: Commune | None = None) -> ReponseSkill:
    aujourdhui = date.today().isoformat()
    if commune is None:
        resultat = executeur.executer("trouver_commune", {"ville": ville})
        communes = [Commune(**c) for c in resultat.donnees.get("communes", [])]
        journal.noter("commune", trouvees=[c.code for c in communes])
        if resultat.ok and not communes:
            return ReponseSkill(statut="question", texte=f"Je ne trouve pas la commune « {ville} » en France. Dans quelle ville cherches-tu ?",
                                attente=Attente(skill="explorer_emploi", champ="ville"))
        if len(communes) > 1:
            choix = " ou ".join(f"{c.departement} ({c.code_departement})" for c in communes)
            return ReponseSkill(statut="question", texte=f"Il existe plusieurs villes nommées {communes[0].nom} : {choix}. Laquelle ?",
                                attente=Attente(skill="explorer_emploi", champ="commune",
                                                faits={"candidats": [c.model_dump() for c in communes]}))
        commune = communes[0] if communes else None  # None : service en panne

    lignes: list[str] = []
    sources = [Source(numero=1, titre=f"Recherche d'offres « {metier} »", organisation="France Travail",
                      url=lien_france_travail(metier, commune), consulte_le=aujourdhui)]
    if commune is None:
        lignes.append(f"Je n'arrive pas à vérifier la ville « {ville} » pour le moment.")
    else:
        offres = executeur.executer("chercher_offres", {"metier": metier, "ville": commune.nom})
        o = SortieOffres(**offres.donnees)
        if not offres.ok:
            lignes.append("La recherche d'offres détaillée est indisponible pour le moment.")
        elif o.configure:
            lignes += _presenter_offres(o, metier, commune)
        marche = executeur.executer("tendance_marche", {"code_departement": commune.code_departement})
        if marche.ok:
            lignes.append(_presenter_marche(SortieMarche(**marche.donnees), commune))
            sources.append(Source(numero=2, titre="Offres d'emploi par territoire", organisation="France Travail, via Opendatasoft",
                                  url=URL_JEU_DONNEES, consulte_le=aujourdhui))
    lignes.append(f"Recherche officielle déjà remplie pour « {metier} »" + (f" à {commune.nom}" if commune else "")
                  + " : ouvre le lien [1]" + (", puis ajoute la ville." if commune is None else "."))
    return ReponseSkill(statut="repondu", texte="\n".join(lignes), sources=sources)
