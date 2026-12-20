from typing import Any, TypedDict
from nextstep.models import UserRequest, AgentResponse

class AgentState(TypedDict, total=False):
    request: UserRequest
    intent: str
    selected_skill: str
    profile_gaps: list[str]
    response: AgentResponse
    events: list[dict[str, Any]]
    error: str
