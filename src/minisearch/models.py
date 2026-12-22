"""Неизменяемые объекты для обмена данными между хранилищем, сервисами и интерфейсами."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Document:
    """Снимок документа на момент чтения. При замене создаётся новый объект с тем же ID."""

    id: int
    name: str
    text: str

    def __post_init__(self) -> None:
        """Проверяет идентификатор и название."""
        if self.id < 1 or not self.name.strip():
            raise ValueError("Нужны положительный ID и название документа")


@dataclass(frozen=True)
class SearchQuery:
    """Запрос в режиме AND требует всех слов, в режиме OR достаточно одного."""

    text: str
    mode: str = "AND"

    def __post_init__(self) -> None:
        """Отклоняет неподдерживаемый режим поиска."""
        if self.mode not in ("AND", "OR"):
            raise ValueError("Выберите режим AND или OR")


@dataclass(frozen=True)
class SearchResult:
    """Совпадение с фрагментом исходного текста."""

    id: int
    name: str
    snippet: str


@dataclass(frozen=True)
class Token:
    """Слово для поиска и границы среза text[start:end] в исходном тексте."""

    word: str
    start: int
    end: int
