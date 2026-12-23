"""Interface NEXT STEP : streamlit run app/streamlit_app.py"""
import json
import re
import sys
import uuid
from pathlib import Path
from typing import get_args

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from orientation.knowledge.catalogue import charger_formations  # noqa: E402
from orientation.schemas import Domaine, NiveauEtudes, ProfilEtudiant  # noqa: E402
from orientation.services import profil as service_profil  # noqa: E402
from orientation.services import preferences as service_preferences  # noqa: E402
from orientation.services import memoire as service_memoire  # noqa: E402
from orientation.workflow.graphe import traiter  # noqa: E402

NIVEAUX = {None: "À préciser", "terminale_generale": "Terminale générale", "terminale_techno": "Terminale technologique",
           "terminale_pro": "Terminale professionnelle", "bac+1": "Bac +1", "bac+2": "Bac +2", "bac+3": "Bac +3",
           "bac+4": "Bac +4", "bac+5": "Bac +5"}
MOBILITE = {None: "À préciser", True: "Oui, je peux déménager", False: "Non, je reste dans ma région"}

st.set_page_config(page_title="NEXT STEP", page_icon="🧭", layout="wide")
st.title("🧭 NEXT STEP")
st.caption("Formations, métiers et aides étudiantes — de la Terminale au Bac+5.")
st.markdown("""<style>
@keyframes nextstep-pulse {0%{transform:scale(.92);opacity:.55}50%{transform:scale(1.08);opacity:1}100%{transform:scale(.92);opacity:.55}}
.nextstep-orb{display:inline-block;width:10px;height:10px;border-radius:50%;background:#20a4a8;margin-right:9px;animation:nextstep-pulse 1s ease-in-out infinite}
.nextstep-thinking{padding:10px 14px;border-radius:12px;background:rgba(32,164,168,.09);font-size:.92rem}
</style>""", unsafe_allow_html=True)
st.write("Un assistant d'orientation qui t'aide à comparer des formations, découvrir des métiers et comprendre "
         "les aides étudiantes. Les offres d'emploi/stage et les démarches administratives générales ne font "
         "pas partie de ce MVP. Les réponses s'appuient sur les données locales et signalent leurs limites.")

# --- Mémoire de l'interface (survit aux ré-exécutions du script) ---
if "session_id" not in st.session_state:
    # Le paramètre d'URL permet de retrouver la même mémoire locale après rechargement.
    try:
        session_id = st.query_params.get("session")
    except Exception:
        session_id = None
    if not session_id:
        session_id = uuid.uuid4().hex[:8]
        try:
            st.query_params["session"] = session_id
        except Exception:
            pass
    st.session_state.session_id = session_id
if "history" not in st.session_state:
    st.session_state.history = [
        {"role": item["role"], "content": item["content"]}
        for item in service_memoire.historique_complet(st.session_state.session_id)
    ]
session = st.session_state.session_id


def envoyer(message: str) -> None:
    """Même point d'entrée que la CLI : l'interface ne contient aucune logique d'agent."""
    final = traiter(session, message)
    r = final["resultat"]
    st.session_state.history.append({"role": "user", "content": message})
    st.session_state.history.append({
        "role": "assistant", "content": r["texte"], "sources": r["sources"],
        "skill": final.get("skill"), "statut": r["statut"],
        "chemin": " → ".join(e["nom"] for e in final["trace"] if e["type"] in ("noeud", "decision")),
        "trace": final["trace"]})


def afficher_source(source: str) -> None:
    """Transforme 'Titre — Organisme (vérifié le ...) https://...' en lien cliquable."""
    url = re.search(r"https?://\S+", source)
    if not url:
        st.markdown(f"- {source}")
        return
    titre = source.replace(url.group(), "").strip(" —") or url.group()
    st.markdown(f"- [{titre}]({url.group()})")


# --- Barre latérale : profil modifiable + suivi ---
with st.sidebar:
    st.header("Mon profil")
    st.caption("Facultatif : l'agent remplit aussi ton profil à partir de la conversation. Tu peux le corriger ici.")
    p = service_profil.charger(session)
    with st.form("profil"):
        niveau = st.selectbox("Niveau d'études", list(NIVEAUX), index=list(NIVEAUX).index(p.niveau),
                              format_func=NIVEAUX.get)
        interets = st.multiselect("Domaines qui t'intéressent", list(get_args(Domaine)), default=p.centres_interet)
        region = st.text_input("Région ou ville (facultatif)", value=p.region or "", max_chars=60)
        mobilite = st.selectbox("Prêt·e à déménager ?", list(MOBILITE), index=list(MOBILITE).index(p.mobilite),
                                format_func=MOBILITE.get)
        if st.form_submit_button("Enregistrer mon profil"):
            nouveau = p.model_copy(update={"niveau": niveau, "centres_interet": interets,
                                           "region": region.strip() or None, "mobilite": mobilite})
            service_profil.sauvegarder(session, ProfilEtudiant(**nouveau.model_dump()))
            st.success("Profil enregistré.")
            st.rerun()
    st.info("Ne partage pas de mot de passe, numéro de sécurité sociale, coordonnées bancaires, "
            "adresse précise ou pièce d'identité.")

    st.divider()
    st.subheader("Mes préférences")
    pref = service_preferences.charger(session)
    with st.form("preferences_utilisateur"):
        domaines_pref = st.multiselect("Domaines privilégiés", list(get_args(Domaine)), default=pref.get("domaines", []))
        regions_pref = st.text_input("Régions souhaitées (séparées par des virgules)", value=", ".join(pref.get("regions", [])))
        types_pref = st.multiselect("Types de formation", ["BTS", "BUT", "Licence", "Bachelor", "École", "Master", "Prépa"], default=pref.get("types_formation", []))
        alternance_pref = st.selectbox("Préférence pour l'alternance", ["Sans préférence", "Oui", "Non"], index={None:0, True:1, False:2}.get(pref.get("alternance"), 0))
        modalites_pref = st.multiselect("Modalités", ["Présentiel", "Distanciel", "Hybride"], default=pref.get("modalites", []))
        notes_pref = st.text_area("Autres critères (facultatif)", value=pref.get("notes", ""), max_chars=500)
        if st.form_submit_button("Enregistrer mes préférences"):
            service_preferences.sauvegarder(session, {"domaines": domaines_pref, "regions": [x.strip() for x in regions_pref.split(",") if x.strip()], "types_formation": types_pref, "alternance": {"Sans préférence": None, "Oui": True, "Non": False}[alternance_pref], "modalites": modalites_pref, "notes": notes_pref})
            st.success("Préférences enregistrées.")
            st.rerun()

    st.divider()
    st.subheader("Mon suivi")
    fichier = service_profil.DOSSIER / f"{session}_favoris.json"
    if fichier.exists():
        noms = {f.id: f"{f.nom} ({f.ville})" for f in charger_formations()}
        favoris = json.loads(fichier.read_text(encoding="utf-8"))
        st.caption(f"{len(favoris)} formation(s) enregistrée(s)")
        for fid in favoris:
            st.markdown(f"⭐ {noms.get(fid, fid)}")
    else:
        st.caption("Aucune formation enregistrée pour le moment.")

    st.divider()
    if st.button("🔄 Nouvelle conversation"):
        st.session_state.session_id = uuid.uuid4().hex[:8]
        st.session_state.history = []
        st.rerun()
    if st.button("🗑️ Effacer ma mémoire et mon historique"):
        service_memoire.effacer(session)
        service_profil.sauvegarder(session, ProfilEtudiant())
        service_preferences.supprimer(session)
        for suffix in ("_memoire.json", "_attente.json", "_favoris.json"):
            (service_profil.DOSSIER / f"{session}{suffix}").unlink(missing_ok=True)
        st.session_state.history = []
        st.success("Mémoire locale et préférences effacées pour cette session.")
        st.rerun()
    st.caption(f"Référence de session : {session}")

# --- Conversation ---
for item in st.session_state.history:
    with st.chat_message(item["role"]):
        st.markdown(item["content"])
        if item["role"] == "assistant":
            st.caption(f"Compétence : {item['skill'] or '—'} · Statut : {item['statut']}")
            if item["skill"] == "aides" and item["statut"] == "reponse":
                st.info("Information indicative : vérifie toujours les conditions auprès de l'organisme officiel.")
            if item["sources"]:
                st.markdown("**Sources consultées :**")
                for s in item["sources"]:
                    afficher_source(s)
            with st.expander("Trace d'exécution"):
                st.code(item["chemin"], language=None)
                st.json(item["trace"], expanded=False)

# Approbation humaine : l'agent attend un « oui » avant d'enregistrer
if service_profil.charger_memoire(session).get("action_en_attente"):
    st.warning("Veux-tu enregistrer ces formations dans ton suivi ?")
    col_oui, col_non, _ = st.columns([1, 1, 4])
    if col_oui.button("✅ Oui"):
        envoyer("oui")
        st.rerun()
    if col_non.button("❌ Non"):
        envoyer("non")
        st.rerun()

if prompt := st.chat_input("Ex. : Je suis en terminale à Lyon, quelles formations en informatique ?"):
    with st.chat_message("user"):
        st.markdown(prompt)
    with st.chat_message("assistant"):
        st.markdown('<div class="nextstep-thinking"><span class="nextstep-orb"></span><b>NEXT STEP réfléchit…</b><br><small>Analyse de ta demande et recherche des informations pertinentes.</small></div>', unsafe_allow_html=True)
        with st.spinner(""):
            envoyer(prompt)
    st.rerun()