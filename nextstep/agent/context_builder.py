from nextstep.models import UserRequest

def build_context(request: UserRequest) -> dict:
    """Build a bounded, non-sensitive context for the selected skill."""
    profile = request.profile
    return {
        "age_band": profile.age_band,
        "situation": profile.situation[:500],
        "education_level": profile.education_level,
        "current_status": profile.current_status,
        "target_sector": profile.target_sector,
        "preferred_contract": profile.preferred_contract,
        "location_region": profile.location_region,
        "goals": profile.goals[:10],
        "skills": profile.skills[:30],
        "user_message": request.message[:4000],
    }
