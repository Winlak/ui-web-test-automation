from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True, slots=True)
class Settings:
    database_url: str
    secret_key: str
    test_token: str
    demo_email: str
    demo_password: str


def get_settings() -> Settings:
    return Settings(
        database_url=os.getenv("TASKFORGE_DATABASE_URL", "sqlite:///./taskforge.db"),
        secret_key=os.getenv("TASKFORGE_SECRET_KEY", "taskforge-local-secret"),
        test_token=os.getenv("TASKFORGE_TEST_TOKEN", "local-automation-token"),
        demo_email=os.getenv("TASKFORGE_DEMO_EMAIL", "aqa@example.com"),
        demo_password=os.getenv("TASKFORGE_DEMO_PASSWORD", "Password123!"),
    )
