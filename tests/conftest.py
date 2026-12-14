from pathlib import Path
from shutil import copy

import pytest


@pytest.fixture
def documents(tmp_path: Path) -> Path:
    tests = Path(__file__).parent
    for folder in (tests.parent / "demo", tests / "data"):
        for path in folder.glob("[A-D].*"):
            copy(path, tmp_path)
    return tmp_path


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "test.sqlite"
