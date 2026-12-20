from nextstep.models import UserProfile, UserRequest
from nextstep.agent.harness import AgentHarness
from nextstep.skills.administrative import AdministrativeSkill


def test_moving_house_routes_to_administrative_skill():
    response = AgentHarness().run(UserRequest(message="Je viens de déménager, comment déclarer ma nouvelle adresse ?", session_id="phase4-moving-route"))
    assert response.intent == "administrative"
    assert response.skill == "administrative_guidance"


def test_moving_house_gets_prioritized_organisms(monkeypatch):
    monkeypatch.setattr("nextstep.skills.administrative.get_grounded_guidance", lambda *a, **k: (None, []))
    result = AdministrativeSkill().run(UserRequest(message="Je viens de déménager et je dois déclarer ma nouvelle adresse"))
    steps = " ".join(result.steps).lower()
    assert "caf" in steps
    assert "assurance maladie" in steps
    assert "impôts" in steps
    assert result.needs_clarification is True
    assert result.clarification_question


def test_admin_generic_guidance_asks_for_organism(monkeypatch):
    monkeypatch.setattr("nextstep.skills.administrative.get_grounded_guidance", lambda *a, **k: (None, []))
    result = AdministrativeSkill().run(UserRequest(message="J'ai une démarche administrative à faire"))
    assert result.needs_clarification
    assert "organisme" in result.clarification_question.lower()


def test_employment_uses_profile_context_for_rag(monkeypatch):
    from nextstep.skills.employment import EmploymentSkill
    calls = {}
    def fake(question, profile, domain, fallback_query=""):
        calls.update(question=question, profile=profile, domain=domain)
        return None, []
    monkeypatch.setattr("nextstep.skills.employment.get_grounded_guidance", fake)
    profile = UserProfile(education_level="Bac +3", target_sector="Data", preferred_contract="Alternance")
    EmploymentSkill().run(UserRequest(message="Je cherche une alternance", profile=profile))
    assert calls["profile"].target_sector == "Data"
    assert "insertion professionnelle" in calls["domain"]


def test_profile_context_excludes_sensitive_fields():
    from nextstep.knowledge.guidance import build_profile_context
    profile = UserProfile(current_status="Étudiant·e", target_sector="Data", skills=["Python"])
    context = build_profile_context(profile)
    assert "Étudiant·e" in context and "Python" in context
    assert "adresse" not in context.lower()
