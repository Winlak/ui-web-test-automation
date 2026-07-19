# UI Web Test Automation — TaskForge

Проект UI-автоматизации локального веб-приложения управления задачами. В репозитории есть воспроизводимый стенд, API-подготовка данных, изоляция тестов, диагностические артефакты, Allure и CI.

TaskForge — компактный локальный SUT, намеренно не являющийся центром репозитория. Он нужен, чтобы сценарии было возможно запускать с чистого окружения и чтобы они не зависели от нестабильного публичного сервиса. Визуальная идея интерфейса сохранена в [docs/design/taskforge-concept.png](docs/design/taskforge-concept.png).

## Что проверяется

- успешная авторизация и отклонение неверных реквизитов;
- создание, изменение и удаление задачи в одном критическом E2E-сценарии;
- валидация обязательного названия задачи;
- выход из аккаунта и недоступность защищённого экрана после выхода;
- отображение сущности, быстро подготовленной через технический API.

## Стек

- Python 3.12+;
- Pytest, pytest-xdist и pytest-playwright;
- Playwright (Chromium, Firefox, WebKit);
- Allure Pytest;
- FastAPI + SQLite как компактный локальный SUT;
- Ruff и Mypy для статического контроля.

## Архитектура

```text
app/                         локальный SUT: UI, сессионная авторизация, REST API
tests/
  pages/                     Page Object экрана входа и задач
    components/task_form.py  повторно используемая форма create/edit
  api/task_client.py         технический API только для жизненного цикла данных
  factories/                 уникальные данные, безопасные для xdist
  conftest.py                SUT, storage state, контексты и диагностика
  test_*.py                  независимые пользовательские сценарии
.github/workflows/           headless CI
```

Page Object здесь намеренно небольшой: `LoginPage` и `TasksPage` отражают реальные экраны, а `TaskForm` выделена потому, что одна форма используется и для создания, и для изменения. Нет базовой страницы с универсальными обёртками: Playwright API остаётся видимым в тестах и POM.

## Быстрый старт

Нужен Python 3.12 или новее.

```bash
cd ui-web-test-automation
python -m venv .venv
source .venv/bin/activate
make install
make browsers
make test
```

`make test` запускает disposable FastAPI-стенд сам: для каждого процесса создаётся собственная SQLite-база и выбирается свободный порт. Вручную поднимать приложение для обычного прогона не требуется.

Если Make недоступен, эквивалентные команды:

```bash
python -m pip install -e ".[test,dev]"
python -m playwright install --with-deps chromium firefox webkit
python -m pytest
```

Для просмотра приложения отдельно используйте `make serve`, затем откройте `http://127.0.0.1:8000`. Демо-реквизиты: `aqa@example.com` / `Password123!`.

## Запуски

```bash
# Видимый браузер вместо headless
python -m pytest --headed --browser chromium

# Другой движок
python -m pytest --browser firefox

# Параллельно: собственный SUT и БД на каждый worker
python -m pytest -n auto --browser chromium

# Быстрый критический набор / конкретная категория
python -m pytest -m smoke
python -m pytest -m auth
python -m pytest -m e2e
python -m pytest -m regression

# CI-профиль (даёт стенду больше времени на старт в медленном runner)
python -m pytest --env ci -n 2 --browser chromium
```

Поддерживаемые маркеры: `smoke`, `regression`, `auth`, `e2e`. Они также зарегистрированы в конфигурации, поэтому опечатка в маркере не будет молча проигнорирована.

### Внешний совместимый стенд

По умолчанию запускается локальный SUT. Для уже работающего совместимого окружения передайте его URL через CLI или переменную:

```bash
TASKFORGE_TEST_TOKEN=your-protected-test-token \
python -m pytest --base-url https://test.example.internal --env ci

UI_BASE_URL=https://test.example.internal TASKFORGE_TEST_TOKEN=your-protected-test-token \
python -m pytest
```

Технические endpoint'ы тестового стенда требуют заголовок `X-Test-Token`; токен берётся из `TASKFORGE_TEST_TOKEN`. Скопируйте `.env.example` для локальных переменных. Не добавляйте `.env` в репозиторий.

## Данные, изоляция и storage state

Авторизация выполняется один раз за тестовую сессию в отдельном контексте Playwright. Полученный `storage state` сохраняется в `test-results/auth/aqa-user.json` и используется в свежем изолированном browser context каждого защищённого теста. Тест выхода не влияет на остальные сценарии.

Для подготовки данных применяется закрытый тестовый API, а не UI: это быстрее и оставляет интерфейсу роль проверяемого слоя. `TaskFactory` добавляет имя worker-а, имя теста и UUID-фрагмент; сущности не конфликтуют в `xdist`. Фикстура `task_api` регистрирует каждый созданный объект и удаляет его в `finally`. Дополнительно она удаляет все задачи с namespace текущего теста: это покрывает сущность, созданную через UI, если E2E прервался до шага удаления.

## Allure и диагностика

Allure Results формируются автоматически в `allure-results/` для каждого прогона.

```bash
allure serve allure-results
# или
allure generate allure-results --clean -o allure-report
```

Каждый тестовый контекст начинает Playwright trace. При ошибке в `test-results/<worker>/<test>/` реально сохраняются:

- полный скриншот;
- HTML/DOM страницы;
- журнал browser console;
- `trace.zip` с snapshots, screenshots и source.

Те же файлы прикладываются к Allure. Видеозапись по умолчанию выключена: trace уже даёт достаточно диагностики и не раздувает артефакты. Когда видеозапись нужна для сложного флакa или UX-дефекта, включите её явно:

```bash
python -m pytest --video on
```

В тестах нет `sleep`, `wait_for_timeout` или безусловных retry. Синхронизация построена на локаторах, auto-wait и web-first assertions Playwright.

## Качество кода

```bash
make lint
make format
make typecheck
```

## CI

GitHub Actions запускает headless Chromium на каждый `push` и `pull_request`, выполняет suite с двумя workers и в любом исходе выгружает `allure-results` и `test-results` (включая traces и скриншоты) как артефакты. Публикация репозитория не входит в проект и выполняется только по отдельному решению владельца.
