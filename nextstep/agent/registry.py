from nextstep.skills.administrative import AdministrativeSkill
from nextstep.skills.employment import EmploymentSkill
from nextstep.skills.social_support import SocialSupportSkill
from nextstep.skills.planner import ActionPlannerSkill

SKILL_REGISTRY = {
    "administrative": AdministrativeSkill(),
    "employment": EmploymentSkill(),
    "social_support": SocialSupportSkill(),
    "planning": ActionPlannerSkill(),
}

def get_skill(intent: str):
    """Return only a registered, allow-listed skill."""
    return SKILL_REGISTRY.get(intent)
