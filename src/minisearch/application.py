from pathlib import Path

from .services import DocumentService, IndexService, SearchService
from .sqlite import SQLiteStorage


class Application:
    """Общие сервисы одного экземпляра CLI или сайта."""

    def __init__(self) -> None:
        storage = SQLiteStorage()
        self.docs = DocumentService(storage)
        self.index = IndexService(storage)
        self.search = SearchService(storage)

    def demo(self) -> None:
        for name in ("A.txt", "B.txt"):
            self.docs.import_file(Path(__file__).parent / "demo" / name)
