import logging
from dataclasses import dataclass
from pathlib import Path

from .loader import Loader
from .models import Document, SearchQuery, SearchResult
from .storage import Storage
from .tokenizer import Tokenizer

log = logging.getLogger(__name__)


@dataclass
class DocumentService:
    """Управляет сохранёнными копиями документов."""

    storage: Storage

    def import_file(self, path: Path, doc_id: int | None = None) -> Document:
        """Импортирует файл или заменяет выбранный документ."""
        try:
            text = Loader.read(path)
        except (OSError, ValueError):
            log.warning("Ошибка чтения файла")
            raise
        return self.save(path.name, text, doc_id)

    def save(self, name: str, text: str, doc_id: int | None = None) -> Document:
        """Сохраняет декодированный текст и сразу обновляет индекс."""
        with self.storage.session(write=True) as db:
            doc = db.save(name, text, doc_id)
        log.info("%s id=%d", "Добавление" if doc_id is None else "Замена", doc.id)
        return doc

    def documents(self) -> list[Document]:
        """Показывает коллекцию в порядке ID."""
        with self.storage.session() as db:
            return db.documents()

    def get(self, doc_id: int) -> Document:
        """Открывает сохранённый текст."""
        with self.storage.session() as db:
            return db.get(doc_id)

    def delete(self, doc_id: int) -> None:
        """Удаляет документ из коллекции, сохраняя исходный файл."""
        with self.storage.session(write=True) as db:
            db.delete(doc_id)
        log.info("Удаление id=%d", doc_id)


@dataclass
class IndexService:
    """Управляет полным перестроением индекса."""

    storage: Storage

    def rebuild(self) -> None:
        """Повторно индексирует все тексты одной операцией."""
        with self.storage.session(write=True) as db:
            db.rebuild()
        log.info("Индекс перестроен")


def snippet(text: str, words: set[str]) -> str:
    """Возвращает до 50 символов контекста с каждой стороны первого совпадения."""
    for token in Tokenizer.tokens(text):
        if token.word in words:
            return text[max(0, token.start - 50) : token.end + 50]
    raise RuntimeError("Индекс не соответствует тексту документа")


@dataclass
class SearchService:
    """Ищет документы по инвертированному индексу."""

    storage: Storage

    def search(self, query: SearchQuery) -> list[SearchResult]:
        """Объединяет или пересекает ID и формирует выдачу в порядке ID."""
        words = {token.word for token in Tokenizer.tokens(query.text)}
        if not words:
            log.warning("Пустой запрос")
            raise ValueError("Введите хотя бы одно слово")
        with self.storage.session() as db:
            groups = [set(db.postings(word)) for word in words]
            if query.mode == "AND":
                groups.sort(key=len)
                ids = set.intersection(*groups)
            else:
                ids = set.union(*groups)
            results = []
            for doc_id in sorted(ids):
                doc = db.get(doc_id)
                results.append(SearchResult(doc.id, doc.name, snippet(doc.text, words)))
        log.info("Поиск %s, найдено %d", query.mode, len(results))
        return results
