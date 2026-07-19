from __future__ import annotations

from dataclasses import dataclass, field
from uuid import uuid4


@dataclass(slots=True)
class TaskFactory:
    namespace: str
    _counter: int = field(default=0, init=False)

    def payload(self, *, title_prefix: str = "Задача", priority: str = "medium") -> dict[str, str]:
        self._counter += 1
        identifier = f"{self.namespace}-{self._counter}-{uuid4().hex[:6]}"
        return {
            "title": f"{self.namespace} | {title_prefix} {identifier}",
            "description": f"Описание для {identifier}",
            "priority": priority,
        }
