from minisearch.models import SearchQuery
from minisearch.services import DocumentService, IndexService, SearchService
from minisearch.storage import Storage
from tests.reference_scan import full_scan


def test_equivalence(storage: Storage) -> None:
    """Сравнивает выдачу с перебором после каждого изменения коллекции."""
    docs = DocumentService(storage)
    a = docs.save("A", "Python basics")
    b = docs.save("B", "Python testing")
    c = docs.save("C", "Ёж, ёж! Поиск.")
    d = docs.save("D", "Поиск, ёж! ЁЖ.")
    # Размечаем слова вручную. Ошибка в токенизаторе движка тогда
    # не попадёт одновременно и в результат, и в ожидаемый ответ.
    corpus = {
        a.id: {"python", "basics"},
        b.id: {"python", "testing"},
        c.id: {"ёж", "поиск"},
        d.id: {"ёж", "поиск"},
    }

    def compare() -> None:
        """Проверяет состав, порядок и отсутствие дубликатов независимо от индекса."""
        for text, words in [
            ("python testing", {"python", "testing"}),
            ("PYTHON, python!", {"python"}),
            ("Java python", {"java", "python"}),
            ("ЁЖ!", {"ёж"}),
            ("Поиск Java", {"поиск", "java"}),
            ("нет", {"нет"}),
        ]:
            for mode in ("AND", "OR"):
                found = SearchService(storage).search(SearchQuery(text, mode))
                expected = full_scan(corpus, words, mode)
                assert [r.id for r in found] == sorted(expected), (text, mode)

    compare()
    # После замены и удаления обновляем эталон вручную. Перестроение
    # индекса должно оставить эталонную выдачу без изменений.
    docs.save("A", "Java", a.id)
    corpus[a.id] = {"java"}
    compare()
    docs.delete(b.id)
    del corpus[b.id]
    compare()
    IndexService(storage).rebuild()
    compare()
