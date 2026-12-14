import re
from collections import Counter
from collections.abc import Iterator

from .models import Token


class Tokenizer:
    """Общие правила для текста и поискового запроса."""

    @staticmethod
    def tokens(text: str) -> Iterator[Token]:
        """Выделяет буквы и цифры Unicode, сохраняя исходные позиции."""
        for match in re.finditer(r"[^\W_]+", text):
            yield Token(match.group().casefold(), match.start(), match.end())

    @staticmethod
    def counts(text: str) -> Counter[str]:
        """Считает вхождения каждого нормализованного слова."""
        return Counter(token.word for token in Tokenizer.tokens(text))
