import subprocess
import sys
from pathlib import Path

import pytest

from minisearch.models import SearchQuery
from minisearch.services import SearchService
from minisearch.sqlite import SQLiteCollection, SQLiteStorage
from tests.reference_scan import full_scan


def test_restart(
    db_path: Path, documents: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Загружает данные в отдельном процессе и читает их без исходных файлов."""
    subprocess.run(
        [
            sys.executable,
            "-c",
            """
from pathlib import Path
from minisearch.services import DocumentService
from minisearch.sqlite import SQLiteStorage
docs = DocumentService(SQLiteStorage(Path("test.sqlite")))
docs.import_file(Path("A.txt"))
docs.import_file(Path("B.txt"))
""",
        ],
        cwd=documents,
        check=True,
        timeout=10,
    )
    # Оставляем только базу, чтобы повторное чтение с диска из A.txt и B.txt
    # не могло скрыть потерю документов при перезапуске.
    for name in ("A.txt", "B.txt"):
        (documents / name).unlink()

    def forbid(self: SQLiteCollection) -> None:
        """Запрещает восстанавливать индекс при открытии."""
        raise AssertionError("Неожиданное перестроение")

    # Если при открытии индекс построится заново, тест не докажет,
    # что связи сохранились между запусками.
    monkeypatch.setattr(SQLiteCollection, "rebuild", forbid)
    storage = SQLiteStorage(db_path)
    with storage.session() as db:
        assert db.postings("python") == {1: 1, 2: 1}
        assert db.get(1).text.strip() == "Python basics"
    results = SearchService(storage).search(SearchQuery("python"))
    assert [(r.id, r.name) for r in results] == [(1, "A.txt"), (2, "B.txt")]

    expected = full_scan(
        {1: {"python", "basics"}, 2: {"python", "testing"}}, {"python"}, "AND"
    )
    assert [r.id for r in results] == sorted(expected)
