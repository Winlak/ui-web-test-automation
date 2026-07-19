from __future__ import annotations

import allure
import pytest
from playwright.sync_api import Page, expect

from tests.pages.tasks_page import TasksPage


@allure.feature("Авторизация")
@allure.story("Выход из аккаунта")
@pytest.mark.auth
@pytest.mark.regression
def test_user_can_log_out(authenticated_page: Page) -> None:
    tasks_page = TasksPage(authenticated_page)

    tasks_page.open()
    expect(tasks_page.title).to_be_visible()
    tasks_page.logout()

    expect(authenticated_page).to_have_url("/login")
    authenticated_page.goto("/tasks")
    expect(authenticated_page).to_have_url("/login")
