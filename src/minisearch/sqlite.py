"""Хранение текстов и инвертированного индекса в одном файле SQLite."""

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

# documents хранит копии текстов, terms даёт каждому слову один ID.
# В postings пара (term_id, doc_id) уникальна, повторы учитывает frequency.
# Первичный ключ ускоряет поиск по слову, а индекс by_document позволяет
# быстро найти все связи документа при замене или удалении.
#
# ON DELETE CASCADE удаляет связи вместе с документом. После удаления
# каждой связи триггер проверяет, осталось ли слово в других документах.
# Если связей больше нет, он удаляет слово из terms.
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
            # Без явного пути берём MINISEARCH_DB или ~/.minisearch/index.sqlite.
            # Относительный путь из переменной считаем от ~/.minisearch, чтобы
            # CLI и сайт открывали одну базу из разных рабочих каталогов.
            base = Path.home() / ".minisearch"
            path = Path(
                os.getenv("MINISEARCH_DB", str(base / "index.sqlite"))
            ).expanduser()
            if not path.is_absolute():
                path = base / path
        self.path = path.resolve()
        # mkdir создаёт недостающие каталоги, connect создаёт сам файл базы.
        # Благодаря IF NOT EXISTS повторный запуск сохраняет данные и индекс.
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def session(self, *, write: bool = False) -> Iterator[Collection]:
        """Фиксирует успешную операцию, при сбое откатывает и закрывает соединение."""
        try:
            # Контекст conn фиксирует транзакцию при успехе и откатывает её
            # при исключении. Затем closing закрывает соединение в обоих случаях.
            with closing(sqlite3.connect(self.path)) as conn, conn:
                # Внешние ключи и каскадное удаление включаются для каждого соединения.
                conn.execute("PRAGMA foreign_keys = ON")
                # IMMEDIATE резервирует право записи до изменения таблиц.
                # При чтении обычный BEGIN даёт согласованный снимок индекса и текстов.
                conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                # Здесь управление переходит в блок with сервиса. Все его запросы
                # используют одно соединение до выхода из блока.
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
        # JOIN находит связи по ID слова. Из пар (doc_id, frequency)
        # получается словарь, а для неизвестного слова он останется пустым.
        rows = self.conn.execute(
            """
            SELECT postings.doc_id, postings.frequency
            FROM terms
            JOIN postings ON postings.term_id = terms.id
            WHERE terms.word = ?
            """,
            (word,),
        )
        return dict(rows)

    def _save_postings(self, doc_id: int, frequencies: dict[str, int]) -> None:
        """Записывает частоты одного документа при сохранении и перестроении."""
        # Шаг 1. Добавляем в словарь новые слова. У знакомых уже есть ID.
        # executemany выполняет один запрос для каждого набора параметров.
        self.conn.executemany(
            """
            INSERT INTO terms(word) VALUES (?)
            ON CONFLICT(word) DO NOTHING
            """,
            ((word,) for word in frequencies),
        )

        # Шаг 2. Подставляем ID слова и записываем одну связь на каждое
        # уникальное слово. Например, два «кот» дают одну строку с частотой 2.
        self.conn.executemany(
            """
            INSERT INTO postings(term_id, doc_id, frequency)
            VALUES ((SELECT id FROM terms WHERE word = ?), ?, ?)
            """,
            ((word, doc_id, count) for word, count in frequencies.items()),
        )

    def save(self, name: str, text: str, doc_id: int | None) -> Document:
        """Записывает текст и заменяет его связи в одной транзакции."""
        frequencies = Tokenizer.counts(text)
        # total() учитывает все повторы. Например, в «кот кот дом» три токена,
        # хотя в словаре частот всего два ключа.
        fields = (name, text, frequencies.total())
        if doc_id is None:
            # SQLite выдаёт ID новой записи. Он понадобится для строк postings.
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
            # Если такого ID нет, прерываем замену до обновления индекса.
            if not changed.rowcount:
                raise LookupError("Документ не найден")
            # Сохраняем ID документа, но удаляем все старые связи, иначе
            # поиск продолжит находить слова из предыдущей версии.
            self.conn.execute("DELETE FROM postings WHERE doc_id=?", (doc_id,))
        doc = Document(doc_id, name, text)
        self._save_postings(doc.id, frequencies)
        return doc

    def delete(self, doc_id: int) -> None:
        """Удаляет документ вместе с зависимыми строками postings."""
        if not self.conn.execute(
            "DELETE FROM documents WHERE id=?", (doc_id,)
        ).rowcount:
            raise LookupError("Документ не найден")

    def rebuild(self) -> None:
        """Восстанавливает словарь и связи из сохранённых текстов."""
        # Таблицу documents оставляем без изменений. Она позволяет восстановить
        # индекс даже после удаления исходных файлов с диска.
        self.conn.execute("DELETE FROM postings")
        self.conn.execute("DELETE FROM terms")

        # Курсор выдаёт строки по одной. В Python не создаём список всех
        # документов, а для индекса нам достаточно ID и исходного текста.
        rows = self.conn.execute("SELECT id, text FROM documents ORDER BY id")
        for doc_id, text in rows:
            frequencies = Tokenizer.counts(text)
            self._save_postings(doc_id, frequencies)
