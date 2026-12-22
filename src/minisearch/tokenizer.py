"""Разбиение текста на слова при индексации, поиске и выборе фрагмента."""

import re
from collections import Counter
from collections.abc import Iterator

from .models import Token


class Tokenizer:
    """Общие правила для текста и поискового запроса."""

    @staticmethod
    def tokens(text: str) -> Iterator[Token]:
        """Выделяет буквы и цифры Unicode, сохраняя исходные позиции."""
        # Шаблон выделяет подряд идущие буквы и цифры. Дефис и подчёркивание
        # разделяют слова, поэтому «Python-3_12» даёт три токена.
        for match in re.finditer(r"[^\W_]+", text):
            # После casefold() длина может измениться («ß» → «ss»). Для показа
            # фрагмента нужны позиции в оригинале, где «ß» занимает один символ.
            yield Token(match.group().casefold(), match.start(), match.end())

    @staticmethod
    def counts(text: str) -> Counter[str]:
        """Считает вхождения каждого нормализованного слова."""
        # Например, для «Ёж, ёж!» в словаре будет одна запись со значением 2.
        return Counter(token.word for token in Tokenizer.tokens(text))
