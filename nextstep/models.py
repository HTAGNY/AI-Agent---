from typing import Literal, Optional
from pydantic import BaseModel, Field
Intent = Literal["administrative","employment","social_support","planning","unknown"]
class UserProfile(BaseModel):
    """Minimal, non-sensitive profile used to personalize guidance."""
    age_band: Literal["18-20","21-23","24-25","not_shared"] = "not_shared"
    situation: str = Field(default="", max_length=500)
    education_level: str = Field(default="", max_length=100)
    current_status: str = Field(default="", max_length=100)
    target_sector: str = Field(default="", max_length=120)
    preferred_contract: str = Field(default="", max_length=80)
    location_region: str = Field(default="", max_length=100)
    goals: list[str] = Field(default_factory=list, max_length=10)
    skills: list[str] = Field(default_factory=list, max_length=30)
class UserRequest(BaseModel):
    message: str = Field(min_length=2, max_length=4000)
    profile: UserProfile = Field(default_factory=UserProfile)
    session_id: str = Field(default="demo-session", max_length=80)
class Source(BaseModel):
    title: str
    organisation: str
    url: str
    purpose: str
    checked_on: str = "2026-12-20"
class SkillResult(BaseModel):
    skill: str
    summary: str
    steps: list[str] = Field(default_factory=list)
    sources: list[Source] = Field(default_factory=list)
    needs_clarification: bool = False
    clarification_question: Optional[str] = None
    disclaimer: str = "Information indicative : vérifiez toujours les conditions auprès de l'organisme officiel."
class AgentResponse(BaseModel):
    intent: Intent
    skill: str
    answer: str
    steps: list[str] = Field(default_factory=list)
    sources: list[Source] = Field(default_factory=list)
    trace_id: str
    needs_clarification: bool = False
    disclaimer: str
