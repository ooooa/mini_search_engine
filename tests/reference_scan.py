from collections.abc import Mapping


def full_scan(corpus: Mapping[int, set[str]], words: set[str], mode: str) -> set[int]:
    """Перебирает вручную размеченные тексты без вызовов движка."""
    matches = set()
    for doc_id, tokens in corpus.items():
        # Проверяем слова по одному, чтобы получить эталонную выдачу
        # независимо от операций над множествами в SearchService.
        check = all if mode == "AND" else any
        if check(word in tokens for word in words):
            matches.add(doc_id)
    return matches
