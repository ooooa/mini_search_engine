import logging
from pathlib import Path

import pytest

from minisearch.models import SearchQuery
from minisearch.services import DocumentService, SearchService
from minisearch.sqlite import SQLiteStorage


def test_logs(db_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    """Проверяет события и ошибки без раскрытия содержимого и запроса."""
    caplog.set_level(logging.INFO)
    storage = SQLiteStorage(db_path)
    docs = DocumentService(storage)
    docs.save("private.txt", "secretcontent")
    SearchService(storage).search(SearchQuery("secretquery"))
    with pytest.raises(LookupError):
        docs.delete(9)
    assert "Добавление id=1" in caplog.text
    assert "найдено 0" in caplog.text
    assert "LookupError" in caplog.text
    for value in ("private.txt", "secretcontent", "secretquery"):
        assert value not in caplog.text
