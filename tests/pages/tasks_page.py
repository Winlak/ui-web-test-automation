from __future__ import annotations

from playwright.sync_api import Locator, Page

from tests.pages.components.task_form import TaskForm


class TasksPage:
    def __init__(self, page: Page) -> None:
        self.page = page
        self.title: Locator = page.get_by_role("heading", name="Мои задачи")
        self.new_task_button: Locator = page.get_by_role("button", name="Новая задача")
        self.logout_button: Locator = page.get_by_role("button", name="Выйти")
        self.form = TaskForm(page)

    def open(self) -> None:
        self.page.goto("/tasks")

    def open_new_task_form(self) -> None:
        self.new_task_button.click()

    def row_by_title(self, title: str) -> Locator:
        return self.page.get_by_test_id("task-row").filter(
            has=self.page.get_by_text(title, exact=True)
        )

    def edit(self, title: str) -> None:
        self.row_by_title(title).get_by_role("button", name="Изменить").click()

    def delete(self, title: str) -> None:
        self.row_by_title(title).get_by_role("button", name="Удалить").click()

    def logout(self) -> None:
        self.logout_button.click()
