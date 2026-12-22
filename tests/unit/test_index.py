from minisearch.storage import InvertedIndex


def test_invariant() -> None:
    """Проверяет связи после замены, перестроения и удаления."""
    index = InvertedIndex()
    a = index.save("A", "Python basics", None)
    b = index.save("B", "Python testing", None)
    assert index.postings("python") == {a.id: 1, b.id: 1}
    index.save("B", "Java java", b.id)
    assert not index.postings("testing")
    assert index.postings("java") == {b.id: 2}
    assert index.postings("python") == {a.id: 1}
    # Повторное построение не должно удваивать частоты.
    index.rebuild()
    index.rebuild()
    assert index.postings("java") == {b.id: 2}
    index.delete(b.id)
    assert not index.postings("java")
    assert index.documents() == [a]


def test_references() -> None:
    """Клиент и второй экземпляр не могут изменить первый индекс через ссылки."""
    first = InvertedIndex()
    second = InvertedIndex()
    first.save("A", "Python", None)
    first.postings("python").clear()
    first.documents().clear()
    assert first.postings("python") == {1: 1}
    assert not second.postings("python")
    assert not second.documents()
