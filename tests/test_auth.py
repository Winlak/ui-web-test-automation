from __future__ import annotations

import allure
import pytest
from playwright.sync_api import Page, expect

from tests.pages.login_page import LoginPage


@allure.feature("Авторизация")
@allure.story("Успешный вход")
@pytest.mark.auth
@pytest.mark.smoke
def test_user_can_sign_in(page: Page) -> None:
    login_page = LoginPage(page)

    login_page.open()
    login_page.login("aqa@example.com", "Password123!")

    expect(page).to_have_url("/tasks")
    expect(page.get_by_role("heading", name="Мои задачи")).to_be_visible()


@allure.feature("Авторизация")
@allure.story("Отклонение неверных реквизитов")
@pytest.mark.auth
@pytest.mark.regression
def test_user_sees_error_for_invalid_credentials(page: Page) -> None:
    login_page = LoginPage(page)

    login_page.open()
    login_page.login("aqa@example.com", "wrong-password")

    expect(login_page.error).to_have_text("Неверный email или пароль.")
    expect(page).to_have_url("/login")
