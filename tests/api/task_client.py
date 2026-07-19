from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import httpx


@dataclass(slots=True)
class TaskApiClient:
    base_url: str
    test_token: str
    _client: httpx.Client = field(init=False)
    _created_task_ids: list[str] = field(default_factory=list, init=False)

    def __post_init__(self) -> None:
        self._client = httpx.Client(
            base_url=self.base_url,
            headers={"X-Test-Token": self.test_token},
            timeout=5.0,
        )

    def create_task(self, payload: dict[str, str]) -> dict[str, Any]:
        response = self._client.post("/api/test/tasks", json=payload)
        response.raise_for_status()
        task = response.json()
        self._created_task_ids.append(task["id"])
        return task

    def delete_task(self, task_id: str) -> None:
        response = self._client.delete(f"/api/test/tasks/{task_id}")
        if response.status_code not in {204, 404}:
            response.raise_for_status()

    def cleanup_by_prefix(self, title_prefix: str) -> None:
        response = self._client.delete("/api/test/tasks", params={"title_prefix": title_prefix})
        response.raise_for_status()

    def cleanup(self) -> None:
        for task_id in reversed(self._created_task_ids):
            self.delete_task(task_id)
        self._created_task_ids.clear()

    def close(self) -> None:
        self._client.close()
