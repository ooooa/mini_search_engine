from pathlib import Path

import pytest

from minisearch.loader import Loader


def test_read(documents: Path) -> None:
    """Читает русский Markdown и английский TXT."""
    assert Loader.read(documents / "C.md").strip() == "Ёж, ёж! Поиск."
    assert Loader.read(documents / "A.txt").strip() == "Python basics"
    assert Loader.decode("a.TXT", b"") == ""


def test_errors(tmp_path: Path) -> None:
    """Проверяет недоступные файлы, формат и кодировку."""
    with pytest.raises(FileNotFoundError, match="не найден"):
        Loader.read(tmp_path / "missing.txt")
    with pytest.raises(OSError, match="прочитать"):
        Loader.read(tmp_path)
    with pytest.raises(ValueError, match="TXT"):
        Loader.decode("a.pdf", b"")
    with pytest.raises(ValueError, match="UTF-8"):
        Loader.decode("a.md", b"\xff")
