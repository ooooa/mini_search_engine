import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from minisearch.services import DocumentService, IndexService
from minisearch.sqlite import SQLiteStorage


@pytest.mark.parametrize("operation", ["add", "replace", "delete", "rebuild"])
def test_rollback(operation: str, db_path: Path) -> None:
    """Прерывает изменение связей и сверяет данные после повторного открытия."""
    storage = SQLiteStorage(db_path)
    docs = DocumentService(storage)
    doc = docs.save("A", "Python python")
    # Триггер имитирует сбой при изменении индекса, когда запись документа
    # уже началась. Для удаления прерываем каскадное удаление связей.
    event = "DELETE" if operation == "delete" else "INSERT"
    with closing(sqlite3.connect(db_path)) as conn:
        conn.execute(f"""
            CREATE TRIGGER fail_write BEFORE {event} ON postings
            BEGIN SELECT RAISE(ABORT, 'test failure'); END
        """)
    with pytest.raises(sqlite3.IntegrityError, match="test failure"):
        if operation == "add":
            docs.save("B", "java")
        elif operation == "replace":
            docs.save("A", "java", doc.id)
        elif operation == "delete":
            docs.delete(doc.id)
        else:
            IndexService(storage).rebuild()
    # Открываем другое соединение, чтобы проверить состояние на диске после отката.
    with SQLiteStorage(db_path).session() as db:
        assert db.documents() == [doc]
        assert db.postings("python") == {doc.id: 2}
        assert not db.postings("java")
