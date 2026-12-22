"""Skill `plan_action` : quoi faire, dans quel ordre, et quand ?

1. Calculer l'échéance avec un outil (un LLM se trompe sur les dates).
2. Garder les étapes qui concernent ce profil et les dater.
3. Présenter le plan avec ses sources.
4. Proposer de l'enregistrer : rien n'est écrit sans un « oui ».
"""
import re

from premierpas.connaissances.recherche import charger_passages
from premierpas.contrats import Attente, ReponseSkill, Source
from premierpas.etapes import CATALOGUE, DELAI_INSCRIPTION_CHOMAGE, Etape
from premierpas.guardrails import normaliser
from premierpas.outils.echeance import ajouter_mois
from premierpas.outils.executeur import Executeur
from premierpas.profil import Profil
from premierpas.traces import Journal

MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre")
PROPOSITION = "Veux-tu que j'enregistre ce plan dans un fichier sur cet ordinateur ? (oui / non)"
PANNE = "Je n'arrive pas à calculer tes échéances pour le moment. Réessaie dans un instant."


def en_lettres(mois: str) -> str:
    annee, numero = mois.split("-")
    return f"{MOIS[int(numero) - 1]} {annee}"


def date_reference(profil: Profil) -> str | None:
    return profil.date_fin_alternance if profil.est_alternant else profil.date_diplome


def choisir_etapes(profil: Profil, aujourd_hui: str) -> list[tuple[str | None, Etape]]:
    """Étapes du profil avec leur mois. Une date passée devient « dès maintenant »."""
    reference = date_reference(profil)
    etapes = [(max(ajouter_mois(reference, e.decalage), aujourd_hui) if reference else None, e)
              for e in CATALOGUE if e.concerne(profil)]
    return sorted(etapes, key=lambda paire: (paire[0] or "", paire[1].decalage))  # tri stable


def _quand(mois: str | None, etape: Etape, aujourd_hui: str) -> str:
    if mois is None:  # date inconnue : on reste relatif
        n = abs(etape.decalage)
        return "à la fin" if n == 0 else f"{n} mois {'avant' if etape.decalage < 0 else 'après'} la fin"
    return "dès maintenant" if mois == aujourd_hui else en_lettres(mois)


def _introduction(profil: Profil, mois_restants: int | None) -> str:
    reference = date_reference(profil)
    if reference is None or mois_restants is None:
        return "Voici ton plan. Sans date précise, les étapes sont placées par rapport à la fin de ta formation :"
    quoi = "Ton contrat d'alternance" if profil.est_alternant else "Ta formation"
    if mois_restants > 0:
        return f"{quoi} se termine en {en_lettres(reference)}, dans {mois_restants} mois. Voici ton plan :"
    verbe = "se termine ce mois-ci" if mois_restants == 0 else f"s'est terminé{'' if profil.est_alternant else 'e'} en {en_lettres(reference)}"
    return f"{quoi} {verbe}. Voici ton plan :"


def _delai_chomage(profil: Profil, aujourd_hui: str) -> str:
    limite = ajouter_mois(profil.date_fin_alternance, DELAI_INSCRIPTION_CHOMAGE)
    if limite < aujourd_hui:
        return " Le délai de 12 mois pour s'inscrire semble dépassé : demande à France Travail s'il peut être prolongé."
    return f" Pour le chômage, l'inscription doit avoir lieu dans les 12 mois, donc avant {en_lettres(limite)}."


def plan_action(profil: Profil, aujourd_hui: str, executeur: Executeur, journal: Journal) -> ReponseSkill:
    reference, mois_restants = date_reference(profil), None
    if reference:
        resultat = executeur.executer("calculer_echeance", {"date_cible": reference, "aujourd_hui": aujourd_hui})
        if not resultat.ok:
            return ReponseSkill(statut="erreur", texte=PANNE)
        mois_restants = resultat.donnees["mois_restants"]

    passages = {(p.fiche, p.section): p for p in charger_passages()}
    lignes, sources, numeros = [_introduction(profil, mois_restants)], [], {}

    def citer(fiche: tuple[str, str]) -> str:
        p = passages[fiche]
        if p.url not in numeros:
            numeros[p.url] = len(numeros) + 1
            sources.append(Source(numero=numeros[p.url], titre=p.titre, organisation=p.organisation,
                                  url=p.url, consulte_le=p.consulte_le))
        return f"[{numeros[p.url]}]"

    etapes = choisir_etapes(profil, aujourd_hui)
    for i, (mois, etape) in enumerate(etapes, 1):
        lignes.append(f"{i}. {_quand(mois, etape, aujourd_hui).capitalize()} — {etape.titre}")
        detail = f"   {etape.detail} " + (citer(etape.fiche) if etape.fiche else "(conseil)")
        if etape.id == "chomage" and profil.date_fin_alternance:
            detail += _delai_chomage(profil, aujourd_hui) + " " + citer(("allocation_chomage", "Inscription et délai"))
        lignes.append(detail)
    journal.noter("plan", etapes=[e.id for _, e in etapes], mois_restants=mois_restants)
    texte = "\n".join(lignes)

    # Demander l'export sans accord : l'exécuteur refuse et donne le numéro à approuver.
    contenu = texte + "\n\nSources\n" + "\n".join(f"[{s.numero}] {s.titre} — {s.url}" for s in sources) + "\n"
    demande = executeur.executer("enregistrer_plan", {"contenu": contenu})
    if demande.statut != "approbation_requise":
        return ReponseSkill(statut="repondu", texte=texte, sources=sources)
    return ReponseSkill(
        statut="question", texte=f"{texte}\n\n{PROPOSITION}", sources=sources,
        attente=Attente(skill="plan_action", champ="export", faits={"contenu": contenu, "demande_id": demande.demande_id}))


def repondre_export(message: str, attente: Attente, executeur: Executeur) -> ReponseSkill | None:
    """`executeur` a reçu l'accord. None : ce n'était ni oui ni non."""
    reponse = re.match(r"(oui|non)\b", normaliser(message).strip())
    if reponse is None:
        return None
    if reponse[1] == "non":
        return ReponseSkill(statut="repondu", texte="D'accord, je n'enregistre rien.")
    resultat = executeur.executer("enregistrer_plan", {"contenu": attente.faits["contenu"]})
    if not resultat.ok:
        return ReponseSkill(statut="erreur", texte="Je n'ai pas pu enregistrer le plan.")
    return ReponseSkill(statut="repondu", texte=f"C'est fait : {resultat.donnees['fichier']}")
