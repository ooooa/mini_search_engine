"""Сравнение двух способов поиска по одной и той же базе SQLite."""

import cProfile
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory

from minisearch.models import SearchQuery, SearchResult
from minisearch.services import SearchService, snippet
from minisearch.sqlite import SQLiteStorage
from minisearch.tokenizer import Tokenizer

# Проверяем три случая — оба слова обязательны, достаточно одного слова,
# совпадений нет. При каждом замере повторяем одинаковые запросы.
QUERIES = (
    SearchQuery("python testing"),
    SearchQuery("testing java", "OR"),
    SearchQuery("missing"),
)


def scan(storage: SQLiteStorage, query: SearchQuery) -> list[SearchResult]:
    """Читает все тексты без обращения к инвертированному индексу."""
    words = set(Tokenizer.counts(query.text))
    hits = []
    with storage.session() as db:
        for doc in db.documents():
            tokens = set(Tokenizer.counts(doc.text))
            # Для AND все слова запроса должны входить в множество слов текста.
            # Для OR достаточно непустого пересечения.
            matches = words <= tokens if query.mode == "AND" else bool(words & tokens)
            if matches:
                hits.append(SearchResult(doc.id, doc.name, snippet(doc.text, words)))
    return hits


def measure(path: Path, size: int) -> None:
    """Готовит базу заданного размера, сверяет выдачу и измеряет оба способа поиска."""
    storage = SQLiteStorage(path)
    with storage.session(write=True) as db:
        # Слово python есть везде, testing лишь в каждом сотом документе.
        # Заполнение базы завершаем до начала измерений.
        for i in range(size):
            text = "Python testing" if i % 100 == 0 else "Python basics"
            db.save(str(i), text, None)
    service = SearchService(storage)

    def full_scan(query: SearchQuery) -> list[SearchResult]:
        """Подставляет ту же базу, чтобы обе функции принимали только запрос."""
        return scan(storage, query)

    for query in QUERIES:
        # Сравниваем и порядок результатов, и фрагменты. Замер имеет смысл,
        # только если обе функции выполняют одну и ту же работу.
        hits = service.search(query)
        if hits != full_scan(query):
            raise AssertionError(f"Выдача различается для {query}")

    def profile(search: Callable[[SearchQuery], list[SearchResult]]) -> float:
        """Возвращает суммарное время пяти серий запросов в секундах."""
        with cProfile.Profile() as profiler:
            for _ in range(5):
                for query in QUERIES:
                    search(query)
        # Сумма собственного времени функций учитывает вложенные вызовы один раз.
        return sum(entry.inlinetime for entry in profiler.getstats())

    print(f"Документов: {size}")
    print(f"Поиск по индексу: {profile(service.search):.3f} с")
    print(f"Полный перебор:   {profile(full_scan):.3f} с")


if __name__ == "__main__":
    # Для каждого размера создаём отдельный файл. При выходе из блока
    # TemporaryDirectory удалит тестовые базы вместе с каталогом.
    with TemporaryDirectory() as folder:
        for size in (100, 1000, 10000):
            measure(Path(folder) / f"{size}.sqlite", size)
