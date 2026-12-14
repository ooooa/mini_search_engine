import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from minisearch.models import SearchQuery
from minisearch.services import DocumentService, IndexService, SearchService
from minisearch.sqlite import SQLiteStorage
from minisearch.storage import Storage


def test_collection(storage: Storage, documents: Path) -> None:
    """Проверяет пустой индекс, импорт, замену, перестроение и удаление."""
    docs = DocumentService(storage)
    index = IndexService(storage)
    index.rebuild()
    path = documents / "A.txt"
    a = docs.import_file(path)
    empty = docs.save(a.name, "")
    assert docs.documents() == [a, empty]
    path.write_text("Java java", encoding="utf-8")
    assert docs.get(a.id) == a
    changed = docs.import_file(path, a.id)
    assert changed.id == a.id and changed != a
    index.rebuild()
    index.rebuild()
    with storage.session() as db:
        assert db.postings("java") == {a.id: 2}
        assert not db.postings("python")
    docs.delete(a.id)
    assert path.exists()
    assert docs.documents() == [empty]
    assert not SearchService(storage).search(SearchQuery("java"))


def test_errors(storage: Storage, tmp_path: Path) -> None:
    """Проверяет сохранность текста при невозможности замены и неверном ID."""
    docs = DocumentService(storage)
    original = docs.save("A", "Python")
    with pytest.raises(LookupError):
        docs.delete(9)
    with pytest.raises(LookupError):
        docs.get(9)
    with pytest.raises(LookupError):
        docs.save("B", "new", 9)
    with pytest.raises(ValueError):
        docs.save(" ", "new", original.id)
    path = tmp_path / "bad.txt"
    path.write_bytes(b"\xff")
    with pytest.raises(ValueError):
        docs.import_file(path, original.id)
    assert docs.documents() == [original]
    with storage.session() as db:
        assert db.postings("python") == {original.id: 1}


def test_unused_terms(db_path: Path) -> None:
    """Удаляет слова без документов, сохраняя общие слова до последней ссылки."""
    docs = DocumentService(SQLiteStorage(db_path))
    a = docs.save("A", "python basics")
    b = docs.save("B", "python testing")
    docs.save("A", "java", a.id)
    with closing(sqlite3.connect(db_path)) as conn:
        assert set(conn.execute("SELECT word FROM terms")) == {
            ("java",),
            ("python",),
            ("testing",),
        }
        docs.delete(b.id)
        assert list(conn.execute("SELECT word FROM terms")) == [("java",)]


def test_relative_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Проверяет общий путь даже после смены рабочего каталога."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("MINISEARCH_DB", "local.sqlite")
    first = SQLiteStorage()
    monkeypatch.chdir(tmp_path)
    assert first.path == SQLiteStorage().path == tmp_path / ".minisearch/local.sqlite"
