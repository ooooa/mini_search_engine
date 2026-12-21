"""Сравнение двух способов поиска по одной и той же базе SQLite."""

import cProfile
import pstats
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory

from minisearch.models import SearchQuery, SearchResult
from minisearch.services import SearchService, snippet
from minisearch.sqlite import SQLiteStorage
from minisearch.tokenizer import Tokenizer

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
            matches = words <= tokens if query.mode == "AND" else bool(words & tokens)
            if matches:
                hits.append(SearchResult(doc.id, doc.name, snippet(doc.text, words)))
    return hits


def measure(path: Path, size: int) -> None:
    storage = SQLiteStorage(path)
    with storage.session(write=True) as db:
        for i in range(size):
            text = "Python testing" if i % 100 == 0 else "Python basics"
            db.save(str(i), text, None)
    service = SearchService(storage)

    def full_scan(query: SearchQuery) -> list[SearchResult]:
        return scan(storage, query)

    for query in QUERIES:
        hits = service.search(query)
        if hits != full_scan(query):
            raise AssertionError(f"Выдача различается для {query}")
        print(size, query, len(hits))

    def profile(search: Callable[[SearchQuery], list[SearchResult]]) -> None:
        with cProfile.Profile() as profiler:
            for _ in range(5):
                for query in QUERIES:
                    search(query)
        print(size, search.__name__)
        pstats.Stats(profiler).sort_stats("cumulative").print_stats(5)

    profile(service.search)
    profile(full_scan)


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        for size in (100, 1000, 10000):
            measure(Path(folder) / f"{size}.sqlite", size)
