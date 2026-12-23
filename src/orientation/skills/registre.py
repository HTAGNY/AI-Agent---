"""Skills du MVP NEXT STEP : orientation académique et débouchés."""
from orientation.skills.aides import SkillAides
from orientation.skills.formations import SkillFormations
from orientation.skills.metiers import SkillMetiers
from orientation.skills.parcours import SkillParcours
from orientation.skills.discussion import SkillDiscussion
from orientation.skills.suivi import SkillSuivi

SKILLS = {s.nom: s for s in (
    SkillFormations(), SkillMetiers(), SkillAides(),
    SkillParcours(), SkillDiscussion(), SkillSuivi()
)}
