from nextstep.agent.state import save_profile,load_profile
from nextstep.models import UserProfile

def test_profile_persists_between_calls():
    profile=UserProfile(age_band="21-23",situation="Jeune diplômé",goals=["premier emploi"])
    save_profile("test-persistent-session",profile)
    loaded=load_profile("test-persistent-session")
    assert loaded is not None
    assert loaded.age_band=="21-23"
    assert loaded.goals==["premier emploi"]
