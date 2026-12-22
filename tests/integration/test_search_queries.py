import pytest

from minisearch.models import SearchQuery
from minisearch.services import DocumentService, SearchService
from minisearch.storage import Storage


@pytest.mark.parametrize("mode", ["AND", "OR"])
def test_search_three_or_more_words(storage: Storage, mode: str) -> None:
    """Каждое слово влияет на выдачу независимо от порядка обхода множества."""
    docs = DocumentService(storage)
    # Добавляем все непустые сочетания трёх слов и документ без совпадений.
    for text in (
        "python java testing",
        "python java",
        "python testing",
        "java testing",
        "python",
        "java",
        "testing",
        "rust",
    ):
        docs.save(text, text)
    results = SearchService(storage).search(SearchQuery("python java testing", mode))
    expected = [1] if mode == "AND" else list(range(1, 8))
    assert [r.id for r in results] == expected


def test_search_order_with_non_sequential_ids(storage: Storage) -> None:
    """При обходе множества ID 8 может оказаться раньше 1."""
    docs = DocumentService(storage)
    for i in range(1, 9):
        docs.save(str(i), "python" if i in (1, 8) else "java")
    search = SearchService(storage).search
    for mode in ("AND", "OR"):
        assert [r.id for r in search(SearchQuery("python", mode))] == [1, 8]


def test_search_whole_words_only(storage: Storage) -> None:
    """Проверяет границы слова при совпадении с частью более длинного слова."""
    docs = DocumentService(storage)
    docs.save("A", "pythonista mypython")
    match = docs.save("B", "Изучаем Python-3_12!")
    results = SearchService(storage).search(SearchQuery("python"))
    assert [r.id for r in results] == [match.id]


@pytest.mark.parametrize("mode", ["AND", "OR"])
def test_search_repeated_mixed_terms(storage: Storage, mode: str) -> None:
    """Проверяет, что повторы и регистр не меняют поиск по нескольким словам."""
    docs = DocumentService(storage)
    docs.save("A", "python")
    docs.save("B", "python java")
    docs.save("C", "java")
    search = SearchService(storage).search
    expected = search(SearchQuery("python java", mode))
    assert [r.id for r in expected] == ([2] if mode == "AND" else [1, 2, 3])
    assert search(SearchQuery("PYTHON, java python!", mode)) == expected
