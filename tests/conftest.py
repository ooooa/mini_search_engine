from pathlib import Path
from shutil import copy

import pytest


@pytest.fixture
def documents(tmp_path: Path) -> Path:
    """Копирует документы A–D во временный каталог и возвращает путь к нему."""
    # A и B берём из демонстрационных данных, C и D дополняют их кириллицей.
    # Копии можно безопасно изменять и удалять во время теста.
    tests = Path(__file__).parent
    for folder in (tests.parent / "demo", tests / "data"):
        for path in folder.glob("[A-D].*"):
            copy(path, tmp_path)
    return tmp_path


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    """Возвращает путь для временной базы SQLite без создания файла."""
    return tmp_path / "test.sqlite"
