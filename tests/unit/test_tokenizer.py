from minisearch.tokenizer import Tokenizer


def test_words() -> None:
    """Проверяет регистр, разделители, повторы и цифры."""
    assert Tokenizer.counts("Ёж, ёж! Еж-поиск_42") == {
        "ёж": 2,
        "еж": 1,
        "поиск": 1,
        "42": 1,
    }
    assert not Tokenizer.counts("...!")


def test_offsets() -> None:
    """Границы относятся к оригиналу даже при удлинении слова после casefold."""
    text = "ß, Ёж!"
    tokens = list(Tokenizer.tokens(text))
    assert [t.word for t in tokens] == ["ss", "ёж"]
    assert [text[t.start : t.end] for t in tokens] == ["ß", "Ёж"]
