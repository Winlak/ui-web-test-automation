from __future__ import annotations

from playwright.sync_api import Locator, Page


class LoginPage:
    def __init__(self, page: Page) -> None:
        self.page = page
        self.email: Locator = page.get_by_label("Email")
        self.password: Locator = page.get_by_label("Пароль")
        self.submit_button: Locator = page.get_by_role("button", name="Войти")
        self.error: Locator = page.get_by_role("alert")

    def open(self) -> None:
        self.page.goto("/login")

    def login(self, email: str, password: str) -> None:
        self.email.fill(email)
        self.password.fill(password)
        self.submit_button.click()
