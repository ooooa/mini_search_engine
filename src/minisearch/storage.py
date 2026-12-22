"""Интерфейсы хранилища и реализация инвертированного индекса в памяти."""

from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from typing import Protocol

from .models import Document
from .tokenizer import Tokenizer


# Protocol описывает методы, которые нужны сервисам. Класс подходит,
# если его методы совместимы по сигнатурам. Явное наследование не требуется.
class Collection(Protocol):
    """Операции с документами и индексом внутри одной транзакции."""

    def get(self, doc_id: int) -> Document:
        """Возвращает снимок документа по ID."""
        ...

    def documents(self) -> list[Document]:
        """Возвращает документы в порядке ID."""
        ...

    def postings(self, word: str) -> dict[int, int]:
        """Возвращает частоты слова по документам."""
        ...

    def save(self, name: str, text: str, doc_id: int | None) -> Document:
        """Добавляет документ или заменяет существующий."""
        ...

    def delete(self, doc_id: int) -> None:
        """Удаляет документ и связи."""
        ...

    def rebuild(self) -> None:
        """Заново индексирует сохранённые тексты."""
        ...


class Storage(Protocol):
    """Заменяемый источник коллекции для сервисов."""

    def session(self, *, write: bool = False) -> AbstractContextManager[Collection]:
        """Открывает согласованный доступ к коллекции."""
        ...


class InvertedIndex:
    """Коллекция в памяти для автономных проверок."""

    def __init__(self) -> None:
        """Создаёт независимые словари документов и частот."""
        self._docs: dict[int, Document] = {}
        # Слово → ID документа → число вхождений. Например,
        # {'python': {1: 2, 3: 1}} означает два вхождения в документе 1 и одно в 3.
        self._index: dict[str, dict[int, int]] = {}
        self._next_id = 1

    @contextmanager
    def session(self, *, write: bool = False) -> Iterator[Collection]:
        """Предоставляет текущий индекс без подключения к БД."""
        # Словари уже доступны в памяти. Параметр write нужен для общего
        # интерфейса с SQLite, откат транзакций здесь не реализован.
        yield self

    def get(self, doc_id: int) -> Document:
        """Находит документ или сообщает об отсутствии ID."""
        if doc_id not in self._docs:
            raise LookupError("Документ не найден")
        return self._docs[doc_id]

    def documents(self) -> list[Document]:
        """Возвращает снимки в порядке добавления."""
        return list(self._docs.values())

    def postings(self, word: str) -> dict[int, int]:
        """Отдаёт копию частот для защиты индекса от внешних изменений."""
        return self._index.get(word, {}).copy()

    def _index_doc(self, doc: Document) -> None:
        """Связывает слова с ID и частотами."""
        frequencies = Tokenizer.counts(doc.text)
        for word, count in frequencies.items():
            # Отдельный словарь для каждого слова хранит частоты по документам.
            if word not in self._index:
                self._index[word] = {}
            self._index[word][doc.id] = count

    def _unlink(self, doc: Document) -> None:
        """Убирает старые связи и опустевшие списки."""
        # Старый текст подсказывает, какие слова затронуты. Перебирать
        # весь словарь коллекции для удаления одного документа не нужно.
        for word in Tokenizer.counts(doc.text):
            del self._index[word][doc.id]
            if not self._index[word]:
                del self._index[word]

    def save(self, name: str, text: str, doc_id: int | None) -> Document:
        """Записывает новую версию с актуальными частотами."""
        # Сначала проверяем новую версию. Если имя неверное, старые связи
        # останутся целы даже без механизма отката.
        if doc_id is None:
            doc = Document(self._next_id, name, text)
            self._next_id += 1
        else:
            doc = Document(doc_id, name, text)
            previous = self.get(doc_id)
            self._unlink(previous)
        self._docs[doc.id] = doc
        self._index_doc(doc)
        return doc

    def delete(self, doc_id: int) -> None:
        """Удаляет связи и сам документ."""
        self._unlink(self.get(doc_id))
        del self._docs[doc_id]

    def rebuild(self) -> None:
        """Очищает индекс и повторно считает частоты."""
        self._index.clear()
        for doc in self._docs.values():
            self._index_doc(doc)
