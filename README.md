# Mini Search Engine

Учебный проект локального поиска по текстам. Ядро поиска и SQLite доступны через Python. CLI пока выводит справку. Команды управления и сайт запланированы на этап III.

## Установка

Нужны uv и Python 3.12. Из корня проекта выполните `uv sync --locked --no-dev`, затем `.venv/bin/minisearch --help`. Для подробного журнала используйте `.venv/bin/minisearch --verbose`. Настройка переменных окружения не требуется.

## Разработка

```sh
uv sync --locked
uv run pytest -v
uv run mypy src tests scripts
uv run ruff check .
uv run ruff format --check .
```

Пакет расположен в src/minisearch, проверки в tests, демонстрационные документы в demo. См. [план](docs/implementation-plan.md) и [матрицу требований](docs/requirements-matrix.md).

## Проверить поиск

Из корня проекта запустите пример. Он использует временную базу и не меняет личную коллекцию.

```sh
uv run python - <<'PY'
from pathlib import Path
from tempfile import TemporaryDirectory
from minisearch.models import SearchQuery
from minisearch.services import DocumentService, SearchService
from minisearch.sqlite import SQLiteStorage

with TemporaryDirectory() as folder:
    storage = SQLiteStorage(Path(folder) / "demo.sqlite")
    docs = DocumentService(storage)
    docs.import_file(Path("demo/A.txt"))
    b = docs.import_file(Path("demo/B.txt"))
    search = SearchService(storage)
    for mode in ("AND", "OR"):
        hits = search.search(SearchQuery("python testing", mode))
        print(mode, [hit.name for hit in hits])
    docs.delete(b.id)
    print("После удаления", search.search(SearchQuery("python testing")))
PY
```

Ожидается B.txt для AND, A.txt и B.txt для OR, затем пустой список.

Без явного пути SQLiteStorage использует ~/.minisearch/index.sqlite. Переменную MINISEARCH_DB можно задать в оболочке. Относительный путь отсчитывается от ~/.minisearch. Файл .env.example служит примером и не загружается автоматически.

## Отчёты и ограничения

- [Этап I. Проверка установки, CLI и фикстур](docs/stage-1-report.md)
- [Этап II. Модели, алгоритмы, сложность, регрессия и профиль](docs/stage-2-report.md)

Принимаются TXT и MD в UTF-8. Слова состоят из букв и цифр Unicode, разделяются пунктуацией и сравниваются через casefold. Поиск выполняется по сохранённой копии. Для обновления повторно импортируйте файл с тем же ID. Порядок выдачи — по ID. Фразовый поиск, подсветка и TF-IDF запланированы на этап IV.

Регрессия test_unused_terms обнаружила, что после замены документа в SQLite сохранялись слова без ссылок. Триггер удаляет их после удаления последней связи. Профиль поиска воспроизводится командой `uv run python scripts/profile_search.py`.
