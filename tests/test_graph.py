from nextstep.agent.graph import NextStepGraph, LANGGRAPH_AVAILABLE
from nextstep.agent.harness import AgentHarness
from nextstep.models import UserRequest

def test_graph_has_supported_engine():
    graph = NextStepGraph()
    assert graph.engine in {"langgraph", "fallback"}

def test_graph_routes_employment():
    response = AgentHarness().run(UserRequest(message="Je cherche mon premier emploi", session_id="test-employment-route"))
    assert response.intent == "employment"
    assert response.skill == "job_application"

def test_graph_unknown_request_clarifies():
    response = AgentHarness().run(UserRequest(message="Parle-moi de musique", session_id="test-unknown-route"))
    assert response.needs_clarification
    assert response.skill == "clarification"

def test_ollama_config_defaults_to_local_qwen():
    from nextstep.llm.ollama_config import OllamaConfig
    config = OllamaConfig.from_env()
    assert config.base_url.startswith("http://localhost")
    assert config.model
