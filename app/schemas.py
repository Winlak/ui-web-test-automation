from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

Priority = Literal["high", "medium", "low"]


class LoginPayload(BaseModel):
    email: str
    password: str


class TaskPayload(BaseModel):
    title: str
    description: str = ""
    priority: Priority = "medium"


class TaskResponse(TaskPayload):
    id: str
