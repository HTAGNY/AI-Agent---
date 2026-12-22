"""Interface Streamlit de PremierPas.

    py -3.12 -m streamlit run app.py

Ce fichier affiche et transmet ; toutes les décisions restent dans `premierpas/`.
Streamlit relit ce fichier à chaque clic : ce qui doit durer est dans `st.session_state`.
"""
from datetime import date

import streamlit as st

from premierpas.affichage import (EXEMPLES, avec_fichier_temporaire, construire_profil, en_markdown, message_visible,
                                  reponses_rapides, resumer_trace)
from premierpas.agent import Agent
from premierpas.connaissances.recherche import Recherche
from premierpas.llm import ClientOllama
from premierpas.memoire import SKILLS_PRIVEES, Echange, Etat, Memoire
from premierpas.profil import Profil
from premierpas.skills.plan_action import choisir_etapes, en_lettres
from premierpas.traces import Journal
from premierpas.web import Web, charger_env

PARCOURS = {None: "Je ne sais pas encore", "classique": "Formation classique", "apprentissage": "Apprentissage",
            "professionnalisation": "Contrat de professionnalisation"}
SOUHAITS = {None: "Je ne sais pas encore", "rester": "Rester dans mon entreprise", "partir": "Chercher ailleurs",
            "etudes": "Poursuivre mes études"}
NIVEAUX = {None: "Non précisé", 0: "Bac"} | {n: f"Bac+{n}" for n in range(1, 9)}
SKILLS = {"info_demarche": "Démarches", "verifier_aide": "Aides", "explorer_emploi": "Offres d'emploi",
          "analyser_cv": "CV", "plan_action": "Plan d'action"}

st.set_page_config(page_title="PremierPas", page_icon="🎓", layout="wide")


@st.cache_resource(show_spinner="Préparation de l'assistant…")
def preparer_agent(hors_ligne: bool) -> Agent:
    """Un seul agent par mode : il ne garde rien d'une conversation à l'autre."""
    charger_env()
    client = ClientOllama()
    return Agent(client, Recherche(client), Web("rejeu" if hors_ligne else None))


@st.cache_data(ttl=20, show_spinner=False)
def modele_manquant() -> str | None:
    charger_env()
    return ClientOllama().probleme()


# --- État : dans la page, et sur le disque si la personne l'a demandé -----------

def installer(etat: Etat) -> None:
    """Place un état (neuf ou relu) dans la page."""
    st.session_state.update(
        echanges=etat.echanges, profil=etat.profil, attente=etat.attente, plan_donne=etat.plan_donne,
        etapes_faites=etat.etapes_faites, en_cours=None, version=st.session_state.get("version", 0) + 1)


def sauver(creer: bool = False) -> None:
    """Sans effet si la mémoire est coupée. `creer` : la personne vient de l'activer."""
    e = st.session_state
    if e.garder and not creer and not Memoire().active:
        e.avis = "Ta conversation a été effacée depuis un autre onglet : je n'enregistre plus rien ici."
    elif e.garder:
        try:
            Memoire().enregistrer(Etat(profil=e.profil, echanges=e.echanges, attente=e.attente,
                                       plan_donne=e.plan_donne, etapes_faites=e.etapes_faites))
            e.avis = None
        except OSError:
            e.avis = "Je n'ai pas pu enregistrer sur ton ordinateur : la conversation continue sans mémoire."


def changer_memoire() -> None:
    if st.session_state.garder:
        sauver(creer=True)
    else:
        effacer_fichier()


def effacer_fichier() -> bool:
    try:
        Memoire().effacer()
        st.session_state.avis = None
        return True
    except OSError:
        st.session_state.avis = f"Je n'ai pas pu supprimer {Memoire().fichier}. Supprime ce fichier toi-même."
        return False


def nouvelle_conversation() -> None:
    """Le profil et le suivi restent : ils servent aussi à la conversation suivante."""
    e = st.session_state
    installer(Etat(profil=e.profil, plan_donne=e.plan_donne, etapes_faites=e.etapes_faites))
    sauver()


def tout_effacer() -> None:
    effacer_fichier()
    st.session_state.garder = False
    installer(Etat())


def cocher(etape: str) -> None:
    faites = st.session_state.etapes_faites
    st.session_state.etapes_faites = [f for f in faites if f != etape] if etape in faites else [*faites, etape]
    sauver()


# --- Conversation ---------------------------------------------------------------

def ajouter(texte: str) -> None:
    attente = st.session_state.attente
    st.session_state.echanges.append(
        Echange(role="user", texte=texte, prive=attente is not None and attente.skill in SKILLS_PRIVEES))


def envoyer(message: str) -> None:
    """Appelée par un clic ou une saisie : range le message, traité plus bas dans la page."""
    ajouter(message_visible(message, st.session_state.attente))
    st.session_state.en_cours = message


def envoyer_saisie() -> None:
    envoyer(st.session_state.saisie)


def envoyer_fichier(cle: str) -> None:
    if (fichier := st.session_state[cle]) is not None:  # None : fichier retiré par la personne
        ajouter(f"(fichier déposé : {fichier.name})")
        st.session_state.en_cours = (fichier.name, fichier.getvalue())


def traiter(message: str | tuple[str, bytes]) -> None:
    """Un tour de conversation : l'agent reçoit le message, le profil et la question en cours."""
    e, journal = st.session_state, Journal()

    def demander(texte: str):
        return preparer_agent(e.hors_ligne).repondre(texte, e.profil, e.attente, journal)

    try:
        r = demander(message) if isinstance(message, str) else avec_fichier_temporaire(*message, demander)
    except Exception as erreur:  # noqa: BLE001 - la page reste utilisable, le détail va dans les traces
        journal.noter("erreur_interface", type=type(erreur).__name__)
        e.echanges[-1].prive = True  # sans réponse, on ignore de quoi il s'agissait
        e.echanges.append(Echange(role="assistant", texte="Une erreur est survenue. Réessaie, ou reformule ta demande.",
                                  trace=journal.evenements()))
        return
    if r.profil != e.profil:
        e.profil = r.profil
        e.version += 1  # le formulaire se recharge avec les informations relevées
    trace, prive = journal.evenements(), r.destination in SKILLS_PRIVEES
    if prive:
        e.echanges[-1].prive = True  # « je gagne 1 400 €, ai-je droit à… » : connu après le routage seulement
    e.plan_donne = e.plan_donne or any(x["evenement"] == "plan" for x in trace)
    e.attente = r.attente
    e.echanges.append(Echange(role="assistant", texte=r.texte, sources=r.sources, prive=prive,
                              skill=SKILLS.get(r.destination, ""), trace=trace))
    sauver()


def afficher(echange: Echange) -> None:
    with st.chat_message(echange.role):
        st.markdown(en_markdown(echange.texte))
        if echange.sources:
            st.markdown("**Sources**  \n" + "  \n".join(
                f"\\[{s.numero}\\] [{en_markdown(s.titre)}]({s.url}) — {en_markdown(s.organisation)}, consulté le {s.consulte_le}"
                for s in echange.sources))
        if echange.trace:  # absente après une reprise : elle reste dans le journal
            with st.expander(f"Comment j'ai répondu{' · ' + echange.skill if echange.skill else ''}"):
                st.dataframe(resumer_trace(echange.trace), hide_index=True, use_container_width=True)


def choisir(titre: str, choix: dict, actuel):
    """Liste déroulante : affiche les libellés, renvoie la valeur du profil."""
    valeurs, libelles = list(choix), list(choix.values())
    return valeurs[libelles.index(st.selectbox(titre, libelles, valeurs.index(actuel)))]


def formulaire_profil() -> None:
    p, v = st.session_state.profil, st.session_state.version
    with st.form(f"profil_{v}"):
        saisie = {
            "parcours": choisir("Parcours", PARCOURS, p.parcours),
            "niveau_diplome": choisir("Niveau d'études", NIVEAUX, p.niveau_diplome),
            "date_diplome": st.text_input("Diplôme obtenu en", p.date_diplome and en_lettres(p.date_diplome) or "",
                                          placeholder="septembre 2027"),
            "date_fin_alternance": st.text_input("Fin de l'alternance", p.date_fin_alternance
                                                 and en_lettres(p.date_fin_alternance) or "", placeholder="septembre 2027"),
            "souhait": choisir("Après l'alternance", SOUHAITS, p.souhait),
            "metier_vise": st.text_input("Métier visé", p.metier_vise or "", max_chars=100),
            "ville": st.text_input("Ville", p.ville or "", max_chars=100),
            "age": st.number_input("Âge", 15, 99, p.age, placeholder="Non précisé"),
        }
        if st.form_submit_button("Mettre à jour", use_container_width=True):
            profil, probleme = construire_profil(saisie)
            if profil is None:
                st.error(probleme)
            else:
                st.session_state.profil = profil
                sauver()
                st.success("Profil mis à jour.")


def suivi() -> None:
    """Les étapes sont recalculées depuis le profil : changer une date met le suivi à jour."""
    e = st.session_state
    if not e.plan_donne:
        return
    etapes = choisir_etapes(e.profil, f"{date.today():%Y-%m}")
    st.subheader("Mon suivi")
    st.caption(f"{sum(etape.id in e.etapes_faites for _, etape in etapes)} étape(s) faite(s) sur {len(etapes)}")
    for mois, etape in etapes:
        st.checkbox(f"{etape.titre}{f' ({en_lettres(mois)})' if mois else ''}", etape.id in e.etapes_faites,
                    key=f"suivi_{e.version}_{etape.id}", on_change=cocher, args=(etape.id,))


def barre_laterale() -> None:
    with st.sidebar:
        st.button("Nouvelle conversation", on_click=nouvelle_conversation, use_container_width=True)
        st.toggle("Démonstration hors ligne", key="hors_ligne",
                  help="Offres fictives et données enregistrées, sans Internet. Essaie « data analyst » à Lyon.")
        st.toggle("Garder ma conversation", key="garder", on_change=changer_memoire,
                  help=f"Enregistre ton profil, ta conversation et ton suivi sur cet ordinateur ({Memoire().fichier}), "
                       "pendant 90 jours. Jamais ton CV, ni les échanges sur les aides. Couper efface le fichier.")
        if st.session_state.avis:
            st.warning(st.session_state.avis)
        suivi()
        st.subheader("Mon profil")
        st.caption("Facultatif. Je le complète avec ce que tu m'écris. " + (
            "Il est gardé sur cet ordinateur." if st.session_state.garder else "Il disparaît quand tu fermes la page."))
        formulaire_profil()
        st.button("Effacer ma conversation et mon profil", on_click=tout_effacer, use_container_width=True,
                  help="Les plans que tu as fait enregistrer (dossier exports) et le journal technique restent.")


def repondre_a_la_question() -> None:
    """Boutons et dépôt de fichier, selon la question en cours."""
    e = st.session_state
    tour = len(e.echanges)  # clés différentes à chaque tour : un ancien clic ne revient pas
    if e.attente and e.attente.champ in ("cv", "annonce"):
        nom = "ton CV" if e.attente.champ == "cv" else "l'annonce"
        cle = f"fichier_{tour}"
        st.file_uploader(f"Dépose {nom} (ou colle le texte en bas de la page)", ["pdf", "docx", "txt", "md"],
                         key=cle, on_change=envoyer_fichier, args=(cle,))
    if choix := reponses_rapides(e.attente):
        for colonne, texte in zip(st.columns(len(choix)), choix):
            colonne.button(texte, key=f"choix_{tour}_{texte}", on_click=envoyer, args=(texte,), use_container_width=True)


if "echanges" not in st.session_state:  # première ouverture de la page : reprendre s'il y a lieu
    etat, avis = Memoire().charger()
    installer(etat or Etat())
    st.session_state.garder = etat is not None  # jamais actif sur un fichier qu'on n'a pas su lire
    st.session_state.avis = avis
barre_laterale()

st.title("PremierPas")
st.caption("De la fin des études au premier emploi : démarches, aides, offres, CV et plan d'action.")
if probleme := modele_manquant():
    st.error(probleme)
if st.session_state.hors_ligne:
    st.warning("Démonstration hors ligne : les offres affichées sont fictives.")

accueil = st.empty()  # emplacement fixe : les exemples disparaissent dès le premier message
if not st.session_state.echanges:
    with accueil.container():
        st.write("Pose ta question en bas de la page, ou commence par un exemple :")
        for titre, exemple in EXEMPLES.items():
            st.button(f"{titre} — « {exemple} »", key=f"exemple_{titre}", on_click=envoyer, args=(exemple,))
        st.caption("N'écris jamais de mot de passe, de numéro de sécurité sociale ni d'IBAN.")

for echange in st.session_state.echanges:
    afficher(echange)
st.chat_input("Écris ta question ou ta réponse", key="saisie", on_submit=envoyer_saisie)

if (message := st.session_state.en_cours) is not None:
    st.session_state.en_cours = None  # vidé avant le traitement : jamais traité deux fois
    with st.chat_message("assistant"), st.spinner("Je réfléchis…"):
        traiter(message)
    st.rerun()  # réaffiche la page avec la réponse et le profil à jour
repondre_a_la_question()
