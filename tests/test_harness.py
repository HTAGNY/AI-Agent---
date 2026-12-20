from nextstep.models import UserRequest
from nextstep.agent.harness import AgentHarness
def test_employment_routes():
    r=AgentHarness().run(UserRequest(message="Je cherche mon premier emploi", session_id="test-employment-route"))
    assert r.intent=="employment" and r.skill=="job_application"
def test_admin_routes():
    r=AgentHarness().run(UserRequest(message="Je veux m'inscrire à France Travail", session_id="test-admin-route"))
    assert r.intent=="administrative" and r.skill=="administrative_guidance"
def test_unknown_clarifies():
    r=AgentHarness().run(UserRequest(message="Parle-moi de musique", session_id="test-unknown-route"))
    assert r.needs_clarification and r.skill=="clarification"
def test_source_urls_https():
    r=AgentHarness().run(UserRequest(message="Comment trouver mon premier emploi ?", session_id="test-source-urls"))
    assert all(s.url.startswith("https://") for s in r.sources)
