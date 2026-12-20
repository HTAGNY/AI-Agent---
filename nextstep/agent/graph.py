"""LangGraph workflow for NEXT STEP.

If LangGraph is not installed, the explicit fallback keeps the academic demo
runnable. The normal project installation includes LangGraph and uses StateGraph.
"""
from __future__ import annotations
import uuid
from typing import Any

from nextstep.agent.router import detect_intent
from nextstep.agent.trace import log_event
from nextstep.agent.state_schema import AgentState
from nextstep.agent.registry import get_skill
from nextstep.agent.context_builder import build_context
from nextstep.agent.state import save_profile, load_profile
from nextstep.agent.profile_manager import merge_profiles, profile_gaps
from nextstep.models import AgentResponse

try:
    from langgraph.graph import StateGraph, END
    LANGGRAPH_AVAILABLE = True
except ImportError:
    StateGraph = None
    END = "__end__"
    LANGGRAPH_AVAILABLE = False

def _classify(state: AgentState) -> dict[str, Any]:
    request = state["request"]
    intent = detect_intent(request.message)
    log_event("intent_detected", {"intent": intent, "session_id": request.session_id})
    return {"intent": intent, "events": state.get("events", []) + [{"event": "intent_detected", "intent": intent}]}

def _prepare_context(state: AgentState) -> dict[str, Any]:
    request = state["request"]
    previous = load_profile(request.session_id)
    merged = merge_profiles(previous, request.profile)
    save_profile(request.session_id, merged)
    enriched_request = request.model_copy(update={"profile": merged})
    context = build_context(enriched_request)
    gaps = profile_gaps(merged, state.get("intent", "unknown"))
    log_event("context_prepared", {"fields": list(context.keys()), "profile_gaps": gaps,
                                    "session_id": request.session_id})
    return {"request": enriched_request, "profile_gaps": gaps,
            "events": state.get("events", []) + [{"event": "context_prepared", "profile_gaps": gaps}]}

def _select_skill(state: AgentState) -> dict[str, Any]:
    intent = state.get("intent", "unknown")
    skill = get_skill(intent)
    if skill is None:
        return {"selected_skill": "clarification",
                "events": state.get("events", []) + [{"event": "clarification_required"}]}
    log_event("skill_selected", {"skill": skill.name})
    return {"selected_skill": skill.name,
            "events": state.get("events", []) + [{"event": "skill_selected", "skill": skill.name}]}

def _route_after_classification(state: AgentState) -> str:
    return "prepare_context" if state.get("intent") != "unknown" else "clarify"

def _run_skill(state: AgentState) -> dict[str, Any]:
    request = state["request"]
    skill = get_skill(state["intent"])
    if skill is None:
        return _clarify(state)
    result = skill.run(request)
    answer = result.summary
    if result.steps:
        answer += "\n\nÉtapes proposées :\n" + "\n".join(
            f"{i+1}. {step}" for i, step in enumerate(result.steps))
    gaps = state.get("profile_gaps", [])
    if result.clarification_question:
        answer += "\n\nPour mieux t'aider : " + result.clarification_question
    elif gaps and not result.needs_clarification:
        answer += "\n\nPour personnaliser la suite, peux-tu préciser : " + ", ".join(gaps) + " ?"
    response = AgentResponse(
        intent=state["intent"], skill=result.skill, answer=answer,
        steps=result.steps, sources=result.sources, trace_id=str(uuid.uuid4()),
        needs_clarification=result.needs_clarification or bool(gaps), disclaimer=result.disclaimer)
    log_event("skill_completed", {"skill": result.skill, "source_count": len(result.sources)})
    return {"response": response, "events": state.get("events", []) + [{"event": "skill_completed"}]}

def _clarify(state: AgentState) -> dict[str, Any]:
    response = AgentResponse(
        intent="unknown", skill="clarification",
        answer="Je peux aider sur les démarches administratives, les aides et l'insertion professionnelle. Peux-tu préciser ton besoin ?",
        trace_id=str(uuid.uuid4()), needs_clarification=True,
        disclaimer="Ne partage pas de mot de passe, numéro de sécurité sociale ou document confidentiel.")
    return {"response": response}

def _build_langgraph():
    workflow = StateGraph(AgentState)
    workflow.add_node("classify", _classify)
    workflow.add_node("prepare_context", _prepare_context)
    workflow.add_node("select_skill", _select_skill)
    workflow.add_node("run_skill", _run_skill)
    workflow.add_node("clarify", _clarify)
    workflow.set_entry_point("classify")
    workflow.add_conditional_edges("classify", _route_after_classification,
                                   {"prepare_context": "prepare_context", "clarify": "clarify"})
    workflow.add_edge("prepare_context", "select_skill")
    workflow.add_conditional_edges(
        "select_skill",
        lambda s: "run_skill" if s.get("selected_skill") != "clarification" else "clarify",
        {"run_skill": "run_skill", "clarify": "clarify"})
    workflow.add_edge("run_skill", END)
    workflow.add_edge("clarify", END)
    return workflow.compile()

class NextStepGraph:
    def __init__(self):
        self._app = _build_langgraph() if LANGGRAPH_AVAILABLE else None

    @property
    def engine(self) -> str:
        return "langgraph" if self._app is not None else "fallback"

    def invoke(self, request):
        initial: AgentState = {"request": request, "events": []}
        if self._app is not None:
            result = self._app.invoke(initial)
            return result["response"]
        # Explicit deterministic fallback mirrors the same node/edge sequence.
        state = _classify(initial)
        if state["intent"] == "unknown":
            return _clarify({**initial, **state})["response"]
        state = {**initial, **state, **_prepare_context({**initial, **state})}
        state = {**state, **_select_skill(state)}
        if state["selected_skill"] == "clarification":
            return _clarify(state)["response"]
        return _run_skill(state)["response"]
