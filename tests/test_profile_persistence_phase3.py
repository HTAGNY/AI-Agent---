from nextstep.agent.state import load_profile, save_profile
from nextstep.models import UserProfile


def test_extended_profile_fields_persist():
    session = "phase3-profile-persistence-test"
    profile = UserProfile(age_band="18-20", education_level="Bac +3", current_status="Étudiant·e",
                          target_sector="Data", preferred_contract="Alternance", location_region="Île-de-France",
                          goals=["Trouver une alternance"], skills=["Python", "SQL"])
    save_profile(session, profile)
    loaded = load_profile(session)
    assert loaded is not None
    assert loaded.education_level == "Bac +3"
    assert loaded.target_sector == "Data"
    assert loaded.skills == ["Python", "SQL"]
