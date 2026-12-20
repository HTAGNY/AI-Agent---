from abc import ABC, abstractmethod
from nextstep.models import UserRequest, SkillResult
class Skill(ABC):
    name: str
    @abstractmethod
    def run(self, request: UserRequest) -> SkillResult: ...
