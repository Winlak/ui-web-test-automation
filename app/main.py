from __future__ import annotations

import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import cast
from uuid import uuid4

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, status
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.middleware.sessions import SessionMiddleware

from app.config import get_settings
from app.database import SessionLocal, Task, User, get_session, init_database
from app.schemas import LoginPayload, Priority, TaskPayload, TaskResponse
from app.security import hash_password, passwords_match

ROOT_DIR = Path(__file__).parent
templates = Jinja2Templates(directory=ROOT_DIR / "templates")
settings = get_settings()


def serialize_task(task: Task) -> TaskResponse:
    return TaskResponse(
        id=task.id,
        title=task.title,
        description=task.description,
        priority=cast(Priority, task.priority),
    )


def validate_title(payload: TaskPayload) -> None:
    if not payload.title.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Название обязательно."
        )


def ensure_demo_user() -> None:
    with SessionLocal() as session:
        existing_user = session.scalar(select(User).where(User.email == settings.demo_email))
        if existing_user is None:
            session.add(
                User(
                    id=str(uuid4()),
                    email=settings.demo_email,
                    password_hash=hash_password(settings.demo_password),
                )
            )
            session.commit()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    init_database()
    ensure_demo_user()
    yield


app = FastAPI(title="TaskForge local SUT", lifespan=lifespan)
app.add_middleware(
    SessionMiddleware, secret_key=settings.secret_key, same_site="lax", https_only=False
)
app.mount("/static", StaticFiles(directory=ROOT_DIR / "static"), name="static")


def current_user(request: Request, session: Session = Depends(get_session)) -> User:
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Требуется авторизация."
        )
    user = session.get(User, user_id)
    if user is None:
        request.session.clear()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Сессия не найдена.")
    return user


def require_test_token(x_test_token: str | None = Header(default=None)) -> None:
    if not x_test_token or not secrets.compare_digest(x_test_token, settings.test_token):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Недостаточно прав.")


def test_owner(session: Session) -> User:
    user = session.scalar(select(User).where(User.email == settings.demo_email))
    if user is None:
        raise RuntimeError("Demo user must be initialized before test API calls.")
    return user


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def root(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "index.html")


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request) -> HTMLResponse:
    if request.session.get("user_id"):
        return templates.TemplateResponse(request, "redirect.html", {"destination": "/tasks"})
    return templates.TemplateResponse(request, "login.html")


@app.get("/tasks", response_class=HTMLResponse)
def tasks_page(request: Request) -> HTMLResponse:
    if not request.session.get("user_id"):
        return templates.TemplateResponse(request, "redirect.html", {"destination": "/login"})
    return templates.TemplateResponse(request, "tasks.html")


@app.post("/api/auth/login")
def login(
    payload: LoginPayload, request: Request, session: Session = Depends(get_session)
) -> dict[str, str]:
    user = session.scalar(select(User).where(User.email == payload.email))
    if user is None or not passwords_match(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Неверный email или пароль."
        )
    request.session["user_id"] = user.id
    return {"message": "ok"}


@app.post("/api/auth/logout")
def logout(request: Request) -> dict[str, str]:
    request.session.clear()
    return {"message": "ok"}


@app.get("/api/tasks", response_model=list[TaskResponse])
def list_tasks(
    user: User = Depends(current_user), session: Session = Depends(get_session)
) -> list[TaskResponse]:
    tasks = session.scalars(select(Task).where(Task.owner_id == user.id).order_by(Task.title)).all()
    return [serialize_task(task) for task in tasks]


@app.post("/api/tasks", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(
    payload: TaskPayload,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
) -> TaskResponse:
    validate_title(payload)
    task = Task(
        id=str(uuid4()),
        title=payload.title.strip(),
        description=payload.description.strip(),
        priority=payload.priority,
        owner_id=user.id,
    )
    session.add(task)
    session.commit()
    return serialize_task(task)


@app.put("/api/tasks/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: str,
    payload: TaskPayload,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
) -> TaskResponse:
    validate_title(payload)
    task = session.get(Task, task_id)
    if task is None or task.owner_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Задача не найдена.")
    task.title = payload.title.strip()
    task.description = payload.description.strip()
    task.priority = payload.priority
    session.commit()
    return serialize_task(task)


@app.delete("/api/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: str,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
) -> None:
    task = session.get(Task, task_id)
    if task is None or task.owner_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Задача не найдена.")
    session.delete(task)
    session.commit()


@app.post("/api/test/tasks", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_test_task(
    payload: TaskPayload,
    _: None = Depends(require_test_token),
    session: Session = Depends(get_session),
) -> TaskResponse:
    validate_title(payload)
    task = Task(
        id=str(uuid4()),
        title=payload.title.strip(),
        description=payload.description.strip(),
        priority=payload.priority,
        owner_id=test_owner(session).id,
    )
    session.add(task)
    session.commit()
    return serialize_task(task)


@app.delete("/api/test/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_test_task(
    task_id: str,
    _: None = Depends(require_test_token),
    session: Session = Depends(get_session),
) -> None:
    task = session.get(Task, task_id)
    if task is not None:
        session.delete(task)
        session.commit()


@app.delete("/api/test/tasks", status_code=status.HTTP_204_NO_CONTENT)
def delete_test_tasks_by_prefix(
    title_prefix: str = Query(min_length=1),
    _: None = Depends(require_test_token),
    session: Session = Depends(get_session),
) -> None:
    tasks = session.scalars(
        select(Task).where(
            Task.owner_id == test_owner(session).id, Task.title.startswith(title_prefix)
        )
    ).all()
    for task in tasks:
        session.delete(task)
    session.commit()
