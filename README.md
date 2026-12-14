# Mini Search Engine

Учебный проект локального поиска по текстам. На этапе I доступна справка CLI. Индексация, поиск и сайт запланированы на следующие этапы.

## Установка

Нужны uv и Python 3.12. Из корня проекта выполните `uv sync --locked --no-dev`, затем `.venv/bin/minisearch --help`. Для подробного журнала используйте `.venv/bin/minisearch --verbose`. Настройка переменных окружения не требуется.

## Разработка

```sh
uv sync --locked
uv run pytest -v
uv run mypy src tests
uv run ruff check .
uv run ruff format --check .
```

Пакет расположен в src/minisearch, проверки в tests, демонстрационные документы в demo. См. [план](docs/implementation-plan.md) и [матрицу требований](docs/requirements-matrix.md).
