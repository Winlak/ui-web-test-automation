from __future__ import annotations

import allure
import pytest
from playwright.sync_api import Page, expect

from tests.api.task_client import TaskApiClient
from tests.factories.task_factory import TaskFactory
from tests.pages.tasks_page import TasksPage


@allure.feature("Задачи")
@allure.story("Полный жизненный цикл задачи")
@pytest.mark.e2e
@pytest.mark.smoke
@pytest.mark.regression
def test_user_can_create_edit_and_delete_task(
    authenticated_page: Page,
    task_api: TaskApiClient,
    task_factory: TaskFactory,
) -> None:
    tasks_page = TasksPage(authenticated_page)
    original = task_factory.payload(title_prefix="Создать")
    updated = task_factory.payload(title_prefix="Изменить", priority="high")

    tasks_page.open()
    tasks_page.open_new_task_form()
    expect(tasks_page.form.dialog).to_be_visible()
    tasks_page.form.fill(**original)
    tasks_page.form.submit()
    expect(tasks_page.form.dialog).not_to_be_visible()
    expect(tasks_page.row_by_title(original["title"])).to_be_visible()

    tasks_page.edit(original["title"])
    expect(tasks_page.form.dialog).to_be_visible()
    tasks_page.form.fill(**updated)
    tasks_page.form.submit()
    expect(tasks_page.row_by_title(updated["title"])).to_be_visible()
    expect(tasks_page.row_by_title(updated["title"])).to_contain_text("Высокий")

    tasks_page.delete(updated["title"])
    expect(tasks_page.row_by_title(updated["title"])).to_have_count(0)


@allure.feature("Задачи")
@allure.story("Валидация обязательного названия")
@pytest.mark.regression
def test_task_title_is_required(authenticated_page: Page) -> None:
    tasks_page = TasksPage(authenticated_page)

    tasks_page.open()
    tasks_page.open_new_task_form()
    tasks_page.form.fill(title="", description="Проверка валидации", priority="medium")
    tasks_page.form.submit()

    expect(tasks_page.form.error).to_have_text("Название обязательно.")
    expect(tasks_page.form.dialog).to_be_visible()


@allure.feature("Задачи")
@allure.story("Подготовленные через API данные")
@pytest.mark.regression
def test_user_can_see_task_prepared_via_api(
    authenticated_page: Page,
    task_api: TaskApiClient,
    task_factory: TaskFactory,
) -> None:
    prepared_task = task_api.create_task(
        task_factory.payload(title_prefix="API-подготовка", priority="low")
    )
    tasks_page = TasksPage(authenticated_page)

    tasks_page.open()

    expect(tasks_page.row_by_title(prepared_task["title"])).to_be_visible()
    expect(tasks_page.row_by_title(prepared_task["title"])).to_contain_text("Низкий")
