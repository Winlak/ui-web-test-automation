from __future__ import annotations

from playwright.sync_api import Locator, Page


class TaskForm:
    def __init__(self, page: Page) -> None:
        self.page = page
        self.dialog: Locator = page.get_by_role("dialog")
        self.title = page.get_by_label("Название")
        self.description = page.get_by_label("Описание")
        self.priority = page.get_by_label("Приоритет")
        self.error = page.get_by_role("alert")
        self.save_button = page.get_by_role("button", name="Сохранить")

    def fill(self, *, title: str, description: str, priority: str) -> None:
        self.title.fill(title)
        self.description.fill(description)
        self.priority.select_option(priority)

    def submit(self) -> None:
        self.save_button.click()
