import pytest

from minisearch.models import SearchQuery
from minisearch.services import DocumentService, SearchService
from minisearch.storage import InvertedIndex


@pytest.mark.parametrize("text", ["", "  ", "!,_"])
def test_empty(text: str) -> None:
    """Проверяет запросы без слов."""
    with pytest.raises(ValueError, match="слово"):
        SearchService(InvertedIndex()).search(SearchQuery(text))


def test_workflow() -> None:
    """Повторяет основной сценарий преподавателя с удалением B."""
    index = InvertedIndex()
    docs = DocumentService(index)
    search = SearchService(index).search
    query = SearchQuery("python testing")
    assert search(query) == []
    a = docs.save("A", "Python basics")
    b = docs.save("B", "Python testing")
    assert [r.id for r in search(query)] == [b.id]
    assert [r.id for r in search(SearchQuery("testing python", "OR"))] == [a.id, b.id]
    docs.delete(b.id)
    assert not search(query)
    assert [r.id for r in search(SearchQuery("PYTHON, python!"))] == [a.id]


def test_snippet() -> None:
    """Проверяет исходный регистр и ограничение длины контекста."""
    index = InvertedIndex()
    DocumentService(index).save("C", "до " * 60 + "Ёж!" + " после" * 60)
    (result,) = SearchService(index).search(SearchQuery("ёж"))
    assert result.name == "C"
    assert result.snippet[50:52] == "Ёж"
    # По 50 символов контекста с обеих сторон плюс два символа самого слова.
    assert len(result.snippet) == 102


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Ёж" + "." * 110 + "ёж", "Ёж" + "." * 50),
        ("." * 110 + "Ёж", "." * 50 + "Ёж"),
        ("До Ёж после", "До Ёж после"),
    ],
)
def test_snippet_first_match_and_boundaries(text: str, expected: str) -> None:
    """Проверяет выбор первого совпадения и обрезку фрагмента у границ текста."""
    index = InvertedIndex()
    DocumentService(index).save("A", text)
    (result,) = SearchService(index).search(SearchQuery("ёж"))
    assert result.snippet == expected
