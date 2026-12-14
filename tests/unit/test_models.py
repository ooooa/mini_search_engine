from dataclasses import FrozenInstanceError, replace

import pytest

from minisearch.models import Document, SearchQuery


def test_snapshot() -> None:
    """Проверяет равенство по полям и неизменяемость снимка."""
    doc = Document(1, "A", "Python")
    assert doc == Document(1, "A", "Python")
    assert doc != replace(doc, text="Java")
    with pytest.raises(FrozenInstanceError):
        doc.text = "Java"  # type: ignore[misc]  # Проверка запрета записи во время выполнения.


def test_invalid_fields() -> None:
    """Отклоняет неверный ID, пустое имя и неизвестный режим."""
    with pytest.raises(ValueError):
        Document(0, "A", "")
    with pytest.raises(ValueError):
        Document(1, " ", "")
    with pytest.raises(ValueError):
        SearchQuery("word", "XOR")
