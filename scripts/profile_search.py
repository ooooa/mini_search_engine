import cProfile
import pstats
from pathlib import Path
from tempfile import TemporaryDirectory

from minisearch.models import SearchQuery
from minisearch.services import SearchService
from minisearch.sqlite import SQLiteStorage


def measure(path: Path, size: int) -> None:
    """Измеряет 20 поисков по готовому индексу без времени загрузки."""
    storage = SQLiteStorage(path)
    with storage.session(write=True) as db:
        for i in range(size):
            text = "Python testing" if i % 100 == 0 else "Python basics"
            db.save(str(i), text, None)
    service = SearchService(storage)
    query = SearchQuery("python testing")
    with cProfile.Profile() as profile:
        for _ in range(20):
            results = service.search(query)
            assert len(results) == size // 100
    print(f"{size} документов, совпадений — {len(results)}")
    pstats.Stats(profile).sort_stats("cumulative").print_stats(5)


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        for size in (100, 1000, 10000):
            measure(Path(folder) / f"{size}.sqlite", size)
