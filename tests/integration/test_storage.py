import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from minisearch.models import Document, SearchQuery
from minisearch.services import DocumentService, IndexService, SearchService
from minisearch.sqlite import SQLiteCollection, SQLiteStorage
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
    # Изменения на диске должны попасть в коллекцию только после повторного импорта.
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
    # Смотрим прямо в terms. Пустая выдача не покажет, осталось ли
    # в словаре слово, на которое уже нет ссылок.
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


def test_replace_with_empty_document(storage: Storage) -> None:
    """Проверяет, что пустая версия сохраняет ID и убирает все старые связи."""
    docs = DocumentService(storage)
    original = docs.save("A", "python java")
    docs.save("A", "", original.id)
    assert docs.documents() == [Document(original.id, "A", "")]
    with storage.session() as db:
        assert not db.postings("python")
        assert not db.postings("java")


def test_replace_preserves_shared_terms_and_updates_frequency(storage: Storage) -> None:
    """Проверяет пересчёт частот при замене без потери связей второго документа."""
    docs = DocumentService(storage)
    a = docs.save("A", "python python java")
    b = docs.save("B", "python java")
    docs.save("A", "python rust", a.id)
    with storage.session() as db:
        assert db.postings("python") == {a.id: 1, b.id: 1}
        assert db.postings("java") == {b.id: 1}
        assert db.postings("rust") == {a.id: 1}


def test_duplicate_import_independent_documents(
    storage: Storage, documents: Path
) -> None:
    """Проверяет, что две копии файла получают разные ID и удаляются независимо."""
    docs = DocumentService(storage)
    path = documents / "A.txt"
    first = docs.import_file(path)
    second = docs.import_file(path)
    assert first.id != second.id
    search = SearchService(storage).search
    query = SearchQuery("python")
    assert [r.id for r in search(query)] == [first.id, second.id]
    docs.delete(first.id)
    assert docs.documents() == [second]
    assert [r.id for r in search(query)] == [second.id]


def test_rebuild_streams_documents(db_path: Path) -> None:
    """До получения второго текста в Python первый уже должен быть в индексе."""
    docs = DocumentService(SQLiteStorage(db_path))
    first = docs.save("A", "Python python")
    second = docs.save("B", "Python testing")

    with closing(sqlite3.connect(db_path)) as conn, conn:
        # Наблюдаем за выдачей строк курсором, не измеряя память по порогу,
        # который зависел бы от версии Python и платформы.
        seen: list[int] = []
        probe = conn.cursor()

        def observe(cursor: sqlite3.Cursor, row: tuple) -> tuple:
            """Проверяет состояние индекса в момент чтения следующего документа."""
            seen.append(row[0])
            if row[0] == second.id:
                # Отдельный курсор создан до установки row_factory.
                probe.execute("SELECT doc_id, frequency FROM postings")
                assert probe.fetchall() == [(first.id, 2)]
            return row

        conn.row_factory = observe
        SQLiteCollection(conn).rebuild()
        assert seen == [first.id, second.id]

    with SQLiteStorage(db_path).session() as db:
        assert db.postings("python") == {first.id: 2, second.id: 1}
        assert db.postings("testing") == {second.id: 1}
