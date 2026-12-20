"""Streamlit chat interface for the NEXT STEP personalized guidance prototype."""
import uuid
import streamlit as st

from nextstep.agent.harness import AgentHarness
from nextstep.models import UserProfile, UserRequest
from nextstep.tools.actions import list_actions, save_action_plan, set_action_done

st.set_page_config(page_title="NEXT STEP", page_icon="🧭", layout="wide")
st.title("🧭 NEXT STEP")
st.caption("Avancer dans ses démarches et construire son avenir professionnel.")
st.write("Un assistant d'accompagnement pour les jeunes de 18 à 25 ans. Il t'aide à clarifier ton besoin, explorer des ressources et préparer tes prochaines actions.")

if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())
if "history" not in st.session_state:
    st.session_state.history = []

with st.sidebar:
    st.header("Mon profil")
    st.caption("Facultatif : ces informations servent à adapter les conseils pendant cette conversation.")
    age = st.selectbox("Tranche d'âge", ["not_shared", "18-20", "21-23", "24-25"],
                       format_func=lambda x: "Je préfère ne pas préciser" if x == "not_shared" else x)
    status = st.selectbox("Situation actuelle", ["", "Étudiant·e", "En formation", "En recherche d'emploi", "En emploi", "En alternance", "En reconversion"],
                          format_func=lambda x: x or "À préciser")
    education = st.selectbox("Niveau d'études / formation", ["", "Collège / lycée", "Bac", "Bac +1 / Bac +2", "Bac +3", "Bac +4 / Bac +5", "Autre / en cours"],
                             format_func=lambda x: x or "À préciser")
    sector = st.text_input("Secteur ou domaine qui t'intéresse", max_chars=120)
    contract = st.selectbox("Type de contrat recherché", ["", "Stage", "Alternance", "CDD", "CDI", "Job étudiant", "Pas encore défini"],
                            format_func=lambda x: x or "À préciser")
    region = st.text_input("Région (facultatif)", max_chars=100)
    goal = st.text_input("Ton objectif principal", max_chars=200)
    skills_text = st.text_input("Compétences à valoriser (séparées par des virgules)", max_chars=300)
    st.info("Ne partage pas de mot de passe, numéro de sécurité sociale, coordonnées bancaires, adresse précise ou pièce d'identité.")

    st.divider()
    st.subheader("Mon suivi d'actions")
    tracked_actions = list_actions(st.session_state.session_id)
    if not tracked_actions:
        st.caption("Aucune action enregistrée pour le moment.")
    else:
        completed = sum(action["done"] for action in tracked_actions)
        st.caption(f"{completed}/{len(tracked_actions)} action(s) terminée(s)")
        for action in tracked_actions:
            checked = st.checkbox(
                action["title"], value=action["done"], key=f"tracked_action_{action['id']}"
            )
            if checked != action["done"]:
                set_action_done(st.session_state.session_id, action["id"], checked)
                st.rerun()

profile = UserProfile(
    age_band=age,
    current_status=status,
    education_level=education,
    target_sector=sector.strip(),
    preferred_contract=contract,
    location_region=region.strip(),
    goals=[goal.strip()] if goal.strip() else [],
    skills=[x.strip() for x in skills_text.split(",") if x.strip()][:30],
)

for item in st.session_state.history:
    with st.chat_message(item["role"]):
        st.markdown(item["content"])
        if item.get("sources"):
            st.markdown("**Sources consultées :**")
            for source in item["sources"]:
                st.markdown(f"- [{source['title']}]({source['url']}) — {source['organisation']}")

prompt = st.chat_input("Ex. : Je cherche une alternance dans la data, par où commencer ?")
if prompt:
    st.session_state.history.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
    request = UserRequest(message=prompt, profile=profile, session_id=st.session_state.session_id)
    with st.chat_message("assistant"):
        with st.spinner("NEXT STEP analyse ta demande..."):
            response = AgentHarness().run(request)
        st.markdown(response.answer)
        st.caption(f"Domaine : {response.intent} · Compétence : {response.skill} · Référence : {response.trace_id[:8]}")
        if response.disclaimer:
            st.info(response.disclaimer)
        if response.steps:
            if st.button("Ajouter ces étapes à mon suivi", key=f"save_plan_{response.trace_id}"):
                save_action_plan(st.session_state.session_id, response.steps)
                st.success("Les étapes ont été ajoutées à ton suivi.")
                st.rerun()
        if response.sources:
            st.markdown("**Sources consultées :**")
            for source in response.sources:
                st.markdown(f"- [{source.title}]({source.url}) — {source.organisation}")
    st.session_state.history.append({
        "role": "assistant", "content": response.answer,
        "sources": [source.model_dump() for source in response.sources],
    })
