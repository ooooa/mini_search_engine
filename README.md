# Mini Search Engine

Учебный проект локального поиска по текстам. CLI и локальный сайт FastAPI используют общие сервисы и SQLite.

## Где скачать проект

[Скачать ZIP версии v0.1.1](https://github.com/ooooa/mini_search_engine/archive/refs/tags/v0.1.1.zip) · [Репозиторий GitHub](https://github.com/ooooa/mini_search_engine) · [Код по тегу v0.1.1](https://github.com/ooooa/mini_search_engine/tree/v0.1.1)

Распакуйте архив и откройте каталог с `pyproject.toml`. Если нужен проект с историей изменений, выполните команды ниже.

```sh
git clone --branch v0.1.1 https://github.com/ooooa/mini_search_engine.git
cd mini_search_engine
```

## Установка

Нужны uv и Python 3.12. Из корня проекта выполните `uv sync --locked --no-dev`, затем `.venv/bin/minisearch --help`. Для подробного журнала используйте `.venv/bin/minisearch --verbose`. Настройка переменных окружения не требуется.

## Запуск демонстрации

Для отдельной коллекции выполните в одной оболочке:

```sh
export MINISEARCH_DB="$(mktemp -d)/demo.sqlite"
.venv/bin/minisearch init
.venv/bin/minisearch demo
.venv/bin/minisearch search "python testing" --mode AND
.venv/bin/minisearch serve
```

Откройте [локальный сайт](http://127.0.0.1:8000). Запрос `python testing` найдёт B.txt в AND и оба файла в OR. Откройте B.txt, удалите из коллекции, остановите сервер через Ctrl+C и повторите команду поиска. Ожидается ноль результатов. Повторный запуск demo добавляет ещё две копии.

В разделе «Документы» можно добавить TXT или MD, перестроить индекс и открыть файл для замены. В CLI доступны `add PATH`, `list`, `show ID`, `replace ID PATH`, `delete ID` и `rebuild`. Для одновременного запуска в двух терминалах задайте одинаковый абсолютный MINISEARCH_DB или используйте базу по умолчанию в обоих.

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

## Темы курса и источники

- [Модели](src/minisearch/models.py) используют неизменяемые dataclass. [Хранилища](src/minisearch/storage.py) реализуют общий Protocol. Сервисы получают зависимости через композицию.
- [Поиск](src/minisearch/services.py) объединяет и пересекает множества ID. Генератор токенов выдаёт позиции слов. [SQLite](src/minisearch/sqlite.py) использует контекстные менеджеры транзакций.
- [Отчёт III](docs/stage-3-report.md) содержит результаты сквозных тестов и профиля. Проверки в CI включают pytest, mypy и Ruff.

Постановка и пример A/B взяты из Python Final Project, приложение A, тема 3. Для сайта использованы FastAPI, Uvicorn, python-multipart и Jinja2. Код и тесты этапа III подготовлены с помощью Codex.

## Версия 0.1.1

После рефакторинга в рабочей ветке 73 тестовых случая с учётом параметризации pytest. Из них 14 модульных, 35 интеграционных, 22 сквозных и 2 проверки тестовых данных. [Отчёт о проверке](docs/submission.md) сопоставляет требования преподавателя с кодом и тестами. [GitHub Actions](https://github.com/ooooa/mini_search_engine/actions/workflows/ci.yml) выполняет проверки на push и pull request.

### Базовые возможности

Выпуск включает обязательные функции темы № 3. [План этапа V](docs/stage-5.md) и [протокол проверки](docs/stage-5-report.md) описывают готовность к сдаче. Для ручной проверки есть ещё [пять текстов](demo/documents). На пустой базе добавьте их командой `for file in demo/documents/*.txt; do .venv/bin/minisearch add "$file"; done`. Запрос `Python SQLite` найдёт один документ в AND и три в OR.

### Архитектура

```mermaid
flowchart TB
    cli["Терминал · cli.py<br/>main() проверяет аргументы<br/>execute() вызывает сервис"] --> app["Application · application.py<br/>Создаёт SQLiteStorage и три сервиса<br/>demo() импортирует A и B"]
    web["FastAPI · web.py<br/>create_app() подключает маршруты<br/>page() выводит page.html"] --> app
    app -->|docs| doc["DocumentService<br/>import_file() читает файл<br/>save() добавляет или заменяет<br/>documents() и get() читают<br/>delete() удаляет по ID"]
    app -->|search| search["SearchService<br/>search() разбирает SearchQuery<br/>postings() даёт ID по слову<br/>AND пересекает, OR объединяет<br/>snippet() выделяет фрагмент"]
    app -->|index| idx["IndexService<br/>rebuild() открывает запись<br/>Collection.rebuild() заново<br/>считает частоты по текстам<br/>и сохраняет прежние ID"]
    doc --> port["Storage.session() → Collection<br/>Чтение · get(), documents(), postings()<br/>Запись · save(), delete(), rebuild()"]
    search --> port
    idx --> port
    port --> sql["SQLiteStorage · sqlite.py<br/>session() управляет транзакцией<br/>SQLiteCollection выполняет SQL<br/>_save_postings() записывает частоты"]
    port -.-> mem["InvertedIndex · storage.py<br/>Хранилище в памяти для тестов<br/>_index_doc() добавляет связи<br/>_unlink() удаляет связи"]
    sql --> db[("Общий файл SQLite<br/>documents · ID, имена и тексты<br/>terms · уникальные слова<br/>postings · слово, документ, частота")]
```

Команда CLI и сервер создают отдельные экземпляры Application. Они открывают один файл SQLite. Loader проверяет файлы при импорте, а Tokenizer выделяет слова при индексации и поиске.

### Как проследить построение индекса по коду

1. [Tokenizer.counts](src/minisearch/tokenizer.py) берёт слова из генератора `tokens`. Для «Python, PYTHON!» счётчик `python` сначала равен 1, затем 2.
2. [SQLiteCollection.save](src/minisearch/sqlite.py) сохраняет текст и передаёт частоты в `_save_postings`. У документа с ID 7 будет одна связь с `python` и частотой 2. Искать можно сразу.
3. При `minisearch rebuild` метод `SQLiteCollection.rebuild` заново строит связи из таблицы `documents`. Курсор передаёт Python по одной строке с ID и текстом. Вся операция проходит в одной транзакции. См. [проверку порядка обработки](tests/integration/test_storage.py) и [проверку отката](tests/integration/test_transactions.py).
4. [SearchService._matching_ids](src/minisearch/services.py) объединяет ID по мере чтения для OR. Для AND пересекает множества начиная с самого маленького. Частые слова и большая выдача всё ещё могут потребовать много памяти.

### Как устроен поиск

1. Loader проверяет расширение и кодировку. Tokenizer выдаёт токены через генератор, поэтому для фрагмента можно остановиться на первом совпадении. Подчёркивание и дефис разделяют слова. Ё и Е различаются.
2. Document — неизменяемый снимок. Два снимка равны по всем полям. Замена сохраняет ID и создаёт новый снимок. Старая ссылка продолжает показывать исходный текст. См. [проверку равенства](tests/unit/test_models.py).
3. Инвариант индекса — для каждого слова и ID хранится точное положительное число вхождений. Отсутствие слова означает отсутствие связи. Метод postings возвращает отдельный словарь. Очистка его вызывающим кодом сохраняет индекс, что проверяет [test_references](tests/unit/test_index.py).
4. Application создаётся на команду CLI или на время жизни сайта. DocumentService, IndexService и SearchService получают хранилище через композицию. Protocol задаёт достаточный контракт для SQLite и реализации в памяти, поэтому общий базовый класс им не нужен. Контекстный менеджер ограничивает время жизни соединения и транзакции. Декораторы FastAPI связывают URL с обработчиками. См. [откат при сбое](tests/integration/test_transactions.py).
5. При длине текста L подсчёт частот занимает в среднем O(L). Сохранение и удаление требуют записи или удаления связей для каждого уникального слова с учётом стоимости индексов SQLite. Перестроение повторяет подсчёт для всей коллекции. Для запроса из Q уникальных слов с суммарно P прочитанными связями и K результатами обработка множеств и сортировки в Python занимают в среднем O(P + Q log Q + K log K) плюс разбор запроса. Отдельно оплачиваются обращения к SQLite, чтение текстов совпадений и поиск фрагментов. Частое слово может дать всю коллекцию.

### Измерения

На macOS с Python 3.12.11 команда `uv run python scripts/profile_search.py` сравнила 15 запросов по готовой базе с полным перебором. Значения в секундах включают формирование фрагментов.

| Документов | Индекс | Перебор |
|---:|---:|---:|
| 100 | 0,018 | 0,082 |
| 1 000 | 0,021 | 0,429 |
| 10 000 | 0,085 | 2,919 |

На коротких документах с редкими совпадениями индекс экономит время повторной токенизации. Эти измерения не предсказывают задержку на длинных текстах или при большой выдаче.

### Воспроизведение регрессии

В чистой базе сохранить A и B с общим словом python и разными словами basics и testing. Заменить A на java. Слово basics должно исчезнуть, python должно остаться у B. После удаления B в словаре должно остаться только java. Проверка `uv run pytest -q tests/integration/test_storage.py::test_unused_terms` падает на 0db9d1d и проходит на bb8689c. Старый код удалял связи без очистки словаря. Триггер remove_unused_term проверяет наличие оставшихся связей после каждого удаления.

### Ограничения эксплуатации

Для одного пользователя на локальном компьютере. Сайт слушает 127.0.0.1, по умолчанию порт 8000, другой порт задаётся через `serve --port 8080`. Авторизации нет. Не публикуйте сервер в интернете. Файлы загружаются целиком. Удаление исходника с диска не удаляет копию из SQLite. Для подробного журнала поставьте --verbose перед командой. При ошибке операции CLI возвращает 1, при ошибке аргументов 2. Пустая выдача возвращает 0.
