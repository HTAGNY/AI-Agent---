"""Merge and persist non-sensitive learner profile information."""
from nextstep.models import UserProfile

PROFILE_TEXT_FIELDS = (
    "situation", "education_level", "current_status", "target_sector",
    "preferred_contract", "location_region",
)

def merge_profiles(previous: UserProfile | None, incoming: UserProfile) -> UserProfile:
    """New non-empty values replace old values; blank UI fields never erase context."""
    if previous is None:
        return incoming
    data = previous.model_dump()
    new = incoming.model_dump()
    if incoming.age_band != "not_shared":
        data["age_band"] = incoming.age_band
    for field in PROFILE_TEXT_FIELDS:
        if new[field].strip():
            data[field] = new[field].strip()
    for field in ("goals", "skills"):
        if new[field]:
            data[field] = list(dict.fromkeys(data[field] + new[field]))[:30 if field == "skills" else 10]
    return UserProfile(**data)

def profile_gaps(profile: UserProfile, intent: str) -> list[str]:
    """Return only the most useful missing details for the selected domain."""
    gaps = []
    if intent == "employment":
        if not profile.current_status: gaps.append("situation actuelle")
        if not profile.target_sector and not profile.goals: gaps.append("type de poste ou secteur visé")
    elif intent == "administrative":
        if not profile.situation: gaps.append("démarche et organisme concernés")
    elif intent == "social_support":
        if not profile.goals: gaps.append("type de besoin (logement, ressources, mobilité ou accompagnement)")
    return gaps
