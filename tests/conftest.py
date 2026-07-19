from __future__ import annotations

import os
import re
import socket
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Generator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import allure
import httpx
import pytest
from playwright.sync_api import Browser, BrowserContext, Page, expect

from tests.api.task_client import TaskApiClient
from tests.factories.task_factory import TaskFactory
from tests.pages.login_page import LoginPage

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEMO_EMAIL = "aqa@example.com"
DEMO_PASSWORD = "Password123!"
DEFAULT_TEST_TOKEN = "local-automation-token"


@dataclass(frozen=True, slots=True)
class SutRuntime:
    base_url: str
    test_token: str
    started_locally: bool
    environment: str


@dataclass(frozen=True, slots=True)
class EnvironmentProfile:
    startup_timeout_seconds: float


ENVIRONMENT_PROFILES = {
    "local": EnvironmentProfile(startup_timeout_seconds=15.0),
    "ci": EnvironmentProfile(startup_timeout_seconds=30.0),
}


@dataclass(slots=True)
class ManagedPage:
    page: Page
    context: BrowserContext
    console_messages: list[str]
    artifact_dir: Path


def pytest_addoption(parser: pytest.Parser) -> None:
    group = parser.getgroup("taskforge", "TaskForge SUT options")
    group.addoption(
        "--env",
        action="store",
        choices=("local", "ci"),
        default=os.getenv("TEST_ENV", "local"),
        help="Execution profile: local starts a disposable SUT; ci has CI defaults.",
    )


def pytest_configure(config: pytest.Config) -> None:
    if not config.getoption("base_url") and os.getenv("UI_BASE_URL"):
        config.option.base_url = os.environ["UI_BASE_URL"]
    for marker in ("smoke", "regression", "auth", "e2e"):
        config.addinivalue_line("markers", f"{marker}: TaskForge test category")


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(
    item: pytest.Item, call: pytest.CallInfo[Any]
) -> Generator[None, Any, None]:
    outcome = yield
    report = outcome.get_result()
    setattr(item, f"rep_{report.when}", report)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _worker_name(worker_id: str) -> str:
    return worker_id.replace("gw", "worker-")


def _wait_until_ready(
    base_url: str, process: subprocess.Popen[str], startup_timeout_seconds: float
) -> None:
    deadline = time.monotonic() + startup_timeout_seconds
    with httpx.Client(base_url=base_url, timeout=0.5) as client:
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(
                    "Локальный SUT завершился до готовности. Проверьте test-results/server.log."
                )
            try:
                if client.get("/health").status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            threading.Event().wait(0.1)
    raise TimeoutError(f"Локальный SUT не стал доступен по адресу {base_url}.")


@pytest.fixture(scope="session")
def sut_runtime(
    pytestconfig: pytest.Config,
    tmp_path_factory: pytest.TempPathFactory,
    worker_id: str,
) -> Generator[SutRuntime, None, None]:
    supplied_url = pytestconfig.getoption("base_url")
    environment_name = pytestconfig.getoption("env")
    environment_profile = ENVIRONMENT_PROFILES[environment_name]
    test_token = os.getenv("TASKFORGE_TEST_TOKEN", DEFAULT_TEST_TOKEN)
    if supplied_url:
        yield SutRuntime(
            base_url=supplied_url.rstrip("/"),
            test_token=test_token,
            started_locally=False,
            environment=environment_name,
        )
        return

    worker = _worker_name(worker_id)
    database_path = tmp_path_factory.mktemp(f"taskforge-{worker}") / "taskforge.sqlite3"
    logs_dir = PROJECT_ROOT / "test-results" / worker
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_file = (logs_dir / "server.log").open("w", encoding="utf-8")
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    environment = os.environ.copy()
    environment.update(
        {
            "TASKFORGE_DATABASE_URL": f"sqlite:///{database_path}",
            "TASKFORGE_TEST_TOKEN": test_token,
            "PYTHONPATH": f"{PROJECT_ROOT}{os.pathsep}{environment.get('PYTHONPATH', '')}",
        }
    )
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--log-level",
            "warning",
        ],
        cwd=PROJECT_ROOT,
        env=environment,
        stdout=log_file,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        _wait_until_ready(base_url, process, environment_profile.startup_timeout_seconds)
        yield SutRuntime(
            base_url=base_url,
            test_token=test_token,
            started_locally=True,
            environment=environment_name,
        )
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
        log_file.close()


@pytest.fixture(scope="session")
def base_url(sut_runtime: SutRuntime) -> str:
    return sut_runtime.base_url


@pytest.fixture(scope="session")
def auth_storage_state(browser: Browser, sut_runtime: SutRuntime, worker_id: str) -> Path:
    storage_dir = PROJECT_ROOT / "test-results" / "auth" / _worker_name(worker_id)
    storage_dir.mkdir(parents=True, exist_ok=True)
    state_path = storage_dir / "aqa-user.json"
    context = browser.new_context(base_url=sut_runtime.base_url)
    page = context.new_page()
    login_page = LoginPage(page)
    login_page.open()
    login_page.login(DEMO_EMAIL, DEMO_PASSWORD)
    expect(page).to_have_url(re.compile(r".*/tasks$"))
    context.storage_state(path=state_path)
    context.close()
    return state_path


@pytest.fixture
def browser_page(
    request: pytest.FixtureRequest,
    browser: Browser,
    sut_runtime: SutRuntime,
    worker_id: str,
) -> Generator[Callable[[Path | None], Page], None, None]:
    records: list[ManagedPage] = []
    safe_node_id = re.sub(r"[^a-zA-Z0-9_.-]+", "_", request.node.nodeid)
    artifact_dir = PROJECT_ROOT / "test-results" / _worker_name(worker_id) / safe_node_id

    def create_page(storage_state: Path | None = None) -> Page:
        context_options: dict[str, Any] = {"base_url": sut_runtime.base_url}
        if storage_state is not None:
            context_options["storage_state"] = str(storage_state)
        if request.config.getoption("video") == "on":
            context_options["record_video_dir"] = str(artifact_dir / "video")
        context = browser.new_context(**context_options)
        context.tracing.start(screenshots=True, snapshots=True, sources=True)
        console_messages: list[str] = []
        page = context.new_page()
        page.on(
            "console", lambda message: console_messages.append(f"{message.type}: {message.text}")
        )
        records.append(ManagedPage(page, context, console_messages, artifact_dir))
        return page

    yield create_page

    failed = any(
        getattr(request.node, f"rep_{phase}", None) and getattr(request.node, f"rep_{phase}").failed
        for phase in ("setup", "call")
    )
    for record in records:
        artifact_dir.mkdir(parents=True, exist_ok=True)
        trace_path = artifact_dir / "trace.zip"
        if failed:
            screenshot_path = artifact_dir / "screenshot.png"
            html_path = artifact_dir / "page.html"
            console_path = artifact_dir / "console.log"
            try:
                record.page.screenshot(path=screenshot_path, full_page=True)
                html_path.write_text(record.page.content(), encoding="utf-8")
                console_path.write_text(
                    "\n".join(record.console_messages) or "No console messages.", encoding="utf-8"
                )
                allure.attach.file(
                    str(screenshot_path), "Failure screenshot", allure.attachment_type.PNG
                )
                allure.attach.file(str(html_path), "Page DOM", allure.attachment_type.HTML)
                allure.attach.file(
                    str(console_path), "Browser console", allure.attachment_type.TEXT
                )
            finally:
                record.context.tracing.stop(path=trace_path)
                if trace_path.exists():
                    allure.attach.file(
                        str(trace_path), "Playwright trace", "application/zip", ".zip"
                    )
        else:
            record.context.tracing.stop()
        record.context.close()
        if failed and record.page.video is not None:
            try:
                video_path = record.page.video.path()
                allure.attach.file(video_path, "Failure video", "video/webm", ".webm")
            except Exception:
                pass


@pytest.fixture
def page(browser_page: Callable[[Path | None], Page]) -> Page:
    return browser_page(None)


@pytest.fixture
def authenticated_page(
    browser_page: Callable[[Path | None], Page], auth_storage_state: Path
) -> Page:
    return browser_page(auth_storage_state)


@pytest.fixture
def task_api(
    sut_runtime: SutRuntime, task_factory: TaskFactory
) -> Generator[TaskApiClient, None, None]:
    client = TaskApiClient(sut_runtime.base_url, sut_runtime.test_token)
    try:
        yield client
    finally:
        client.cleanup_by_prefix(task_factory.namespace)
        client.cleanup()
        client.close()


@pytest.fixture
def task_factory(request: pytest.FixtureRequest, worker_id: str) -> TaskFactory:
    test_name = request.node.name[:32]
    return TaskFactory(namespace=f"{_worker_name(worker_id)}-{test_name}")
