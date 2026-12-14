from pathlib import Path

import pytest

from minisearch.sqlite import SQLiteStorage
from minisearch.storage import InvertedIndex, Storage


@pytest.fixture(params=["memory", "sqlite"])
def storage(request: pytest.FixtureRequest, db_path: Path) -> Storage:
    """Создаёт независимую коллекцию для каждого сценария."""
    return InvertedIndex() if request.param == "memory" else SQLiteStorage(db_path)
