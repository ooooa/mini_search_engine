import logging
import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from .models import Document
from .storage import Collection
from .tokenizer import Tokenizer

log = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    text TEXT NOT NULL,
    token_count INTEGER NOT NULL CHECK(token_count >= 0)
);
CREATE TABLE IF NOT EXISTS terms (
    id INTEGER PRIMARY KEY,
    word TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS postings (
    term_id INTEGER NOT NULL REFERENCES terms(id),
    doc_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    frequency INTEGER NOT NULL CHECK(frequency > 0),
    PRIMARY KEY(term_id, doc_id)
);
CREATE INDEX IF NOT EXISTS by_document ON postings(doc_id);
CREATE TRIGGER IF NOT EXISTS remove_unused_term AFTER DELETE ON postings
WHEN NOT EXISTS (SELECT 1 FROM postings WHERE term_id=OLD.term_id)
BEGIN
    DELETE FROM terms WHERE id=OLD.term_id;
END;
"""


class SQLiteStorage:
    """Хранилище с отдельным соединением для каждой операции сервиса."""

    def __init__(self, path: Path | None = None) -> None:
        """Создаёт схему, не перестраивая уже сохранённые данные."""
        if path is None:
            base = Path.home() / ".minisearch"
            path = Path(
                os.getenv("MINISEARCH_DB", str(base / "index.sqlite"))
            ).expanduser()
            if not path.is_absolute():
                path = base / path
        self.path = path.resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def session(self, *, write: bool = False) -> Iterator[Collection]:
        """Фиксирует успешную операцию, при сбое откатывает и закрывает соединение."""
        try:
            with closing(sqlite3.connect(self.path)) as conn, conn:
                conn.execute("PRAGMA foreign_keys = ON")
                conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield SQLiteCollection(conn)
        except (sqlite3.Error, LookupError, ValueError) as error:
            log.error("Ошибка операции SQLite (%s)", type(error).__name__)
            raise


class SQLiteCollection:
    """Выполняет операции внутри текущей транзакции."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        """Принимает открытое соединение хранилища."""
        self.conn = conn

    def get(self, doc_id: int) -> Document:
        """Извлекает текст по ID."""
        row = self.conn.execute(
            "SELECT id, name, text FROM documents WHERE id=?", (doc_id,)
        ).fetchone()
        if row is None:
            raise LookupError("Документ не найден")
        return Document(*row)

    def documents(self) -> list[Document]:
        """Читает все документы по возрастанию ID."""
        rows = self.conn.execute("SELECT id, name, text FROM documents ORDER BY id")
        return [Document(*row) for row in rows]

    def postings(self, word: str) -> dict[int, int]:
        """Находит ID и частоты без чтения текстов."""
        return dict(
            self.conn.execute(
                """SELECT p.doc_id, p.frequency FROM terms t
               JOIN postings p ON t.id=p.term_id WHERE t.word=?""",
                (word,),
            )
        )

    def _link(self, doc_id: int, counts: dict[str, int]) -> None:
        """Сохраняет уникальные слова и их частоты."""
        self.conn.executemany(
            "INSERT INTO terms(word) VALUES (?) ON CONFLICT(word) DO NOTHING",
            ((word,) for word in counts),
        )
        self.conn.executemany(
            """INSERT INTO postings(term_id, doc_id, frequency)
               VALUES ((SELECT id FROM terms WHERE word=?), ?, ?)""",
            ((word, doc_id, count) for word, count in counts.items()),
        )

    def save(self, name: str, text: str, doc_id: int | None) -> Document:
        """Записывает текст и заменяет его связи в одной транзакции."""
        counts = Tokenizer.counts(text)
        fields = (name, text, counts.total())
        if doc_id is None:
            doc_id = self.conn.execute(
                "INSERT INTO documents(name, text, token_count) VALUES (?, ?, ?)",
                fields,
            ).lastrowid
            assert doc_id is not None
        else:
            changed = self.conn.execute(
                "UPDATE documents SET name=?, text=?, token_count=? WHERE id=?",
                (*fields, doc_id),
            )
            if not changed.rowcount:
                raise LookupError("Документ не найден")
            self.conn.execute("DELETE FROM postings WHERE doc_id=?", (doc_id,))
        doc = Document(doc_id, name, text)
        self._link(doc.id, counts)
        return doc

    def delete(self, doc_id: int) -> None:
        """Удаляет документ вместе с зависимыми строками postings."""
        if not self.conn.execute(
            "DELETE FROM documents WHERE id=?", (doc_id,)
        ).rowcount:
            raise LookupError("Документ не найден")

    def rebuild(self) -> None:
        """Восстанавливает словарь и связи из сохранённых текстов."""
        self.conn.execute("DELETE FROM postings")
        self.conn.execute("DELETE FROM terms")
        for doc in self.documents():
            self._link(doc.id, Tokenizer.counts(doc.text))
