"""Операции с коллекцией, общие для командной строки и сайта."""

import logging
from dataclasses import dataclass
from pathlib import Path

from .loader import Loader
from .models import Document, SearchQuery, SearchResult
from .storage import Collection, Storage
from .tokenizer import Tokenizer

log = logging.getLogger(__name__)


@dataclass
class DocumentService:
    """Управляет сохранёнными копиями документов."""

    storage: Storage

    def import_file(self, path: Path, doc_id: int | None = None) -> Document:
        """Импортирует файл или заменяет выбранный документ."""
        try:
            # Читаем и проверяем файл до начала записи, чтобы при ошибке
            # замены прежняя версия документа осталась в коллекции.
            text = Loader.read(path)
        except (OSError, ValueError):
            log.warning("Ошибка чтения файла")
            raise
        return self.save(path.name, text, doc_id)

    def save(self, name: str, text: str, doc_id: int | None = None) -> Document:
        """Сохраняет декодированный текст и сразу обновляет индекс."""
        with self.storage.session(write=True) as db:
            doc = db.save(name, text, doc_id)
        # Сообщаем об успехе после выхода из сессии, когда SQLite уже
        # зафиксировала изменения. Имя и содержимое файла в журнал не попадают.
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
            # Ограничиваем левую границу нулём, иначе отрицательный индекс
            # отсчитает символы от конца строки. Справа Python сам обрежет срез.
            return text[max(0, token.start - 50) : token.end + 50]
    # Сюда попадают только документы, для которых индекс обещал совпадение.
    raise RuntimeError("Индекс не соответствует тексту документа")


@dataclass
class SearchService:
    """Ищет документы по инвертированному индексу."""

    storage: Storage

    def search(self, query: SearchQuery) -> list[SearchResult]:
        """Объединяет или пересекает ID и формирует выдачу в порядке ID."""
        # Множество убирает повторы. Запрос «Python, python!» требует
        # одного обращения к индексу за словом «python».
        words = set()
        for token in Tokenizer.tokens(query.text):
            words.add(token.word)

        if not words:
            log.warning("Пустой запрос")
            raise ValueError("Введите хотя бы одно слово")
        with self.storage.session() as db:
            ids = self._matching_ids(db, words, query.mode)

            # Читаем полные тексты только для найденных ID в той же транзакции.
            # Сортировка задаёт стабильный порядок независимо от обхода множества.
            results = []
            for doc_id in sorted(ids):
                doc = db.get(doc_id)
                fragment = snippet(doc.text, words)
                results.append(SearchResult(doc.id, doc.name, fragment))
        log.info("Поиск %s, найдено %d", query.mode, len(results))
        return results

    @staticmethod
    def _matching_ids(db: Collection, words: set[str], mode: str) -> set[int]:
        """Находит ID для непустого набора слов в режиме AND или OR."""
        # postings возвращает словарь {ID: частота}. Для поиска нужны его ключи.
        if mode == "OR":
            # Добавляем ID сразу в общее множество. Повторы исчезнут сами.
            matches: set[int] = set()
            for word in words:
                postings = db.postings(word)
                matches.update(postings.keys())
            return matches

        # В AND нужны все слова. Если одного нет, совпадений уже не будет.
        groups = []
        for word in words:
            postings = db.postings(word)
            if not postings:
                return set()
            groups.append(set(postings.keys()))

        # Начинаем с самого редкого слова и оставляем только общие ID.
        groups.sort(key=len)
        matches = groups[0]
        for group in groups[1:]:
            matches.intersection_update(group)
            if not matches:
                break
        return matches
