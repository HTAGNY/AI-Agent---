from nextstep.agent.profile_manager import merge_profiles, profile_gaps
from nextstep.models import UserProfile


def test_merge_keeps_existing_values_when_new_profile_is_blank():
    old = UserProfile(age_band="21-23", current_status="Étudiant·e", goals=["alternance"])
    new = UserProfile()
    merged = merge_profiles(old, new)
    assert merged.age_band == "21-23"
    assert merged.current_status == "Étudiant·e"
    assert merged.goals == ["alternance"]


def test_merge_adds_new_profile_information_without_duplicates():
    old = UserProfile(goals=["alternance"], skills=["Python"])
    new = UserProfile(goals=["alternance", "premier emploi"], skills=["Python", "SQL"], target_sector="Data")
    merged = merge_profiles(old, new)
    assert merged.goals == ["alternance", "premier emploi"]
    assert merged.skills == ["Python", "SQL"]
    assert merged.target_sector == "Data"


def test_profile_gaps_are_domain_specific():
    profile = UserProfile(current_status="Étudiant·e")
    assert "type de poste ou secteur visé" in profile_gaps(profile, "employment")
    assert profile_gaps(profile, "planning") == []
