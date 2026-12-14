from dataclasses import dataclass


@dataclass(frozen=True)
class Document:
    """Снимок сохранённого документа."""

    id: int
    name: str
    text: str

    def __post_init__(self) -> None:
        """Проверяет идентификатор и название."""
        if self.id < 1 or not self.name.strip():
            raise ValueError("Нужны положительный ID и название документа")


@dataclass(frozen=True)
class SearchQuery:
    """Запрос с режимом объединения слов."""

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
    """Нормализованное слово и границы исходного слова без правого края."""

    word: str
    start: int
    end: int
