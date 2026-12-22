"""Сборка приложения для запуска из терминала или через браузер."""

from pathlib import Path

from .services import DocumentService, IndexService, SearchService
from .sqlite import SQLiteStorage


class Application:
    """Общие сервисы одного экземпляра CLI или сайта."""

    def __init__(self) -> None:
        """Подключает управление документами, индекс и поиск к одной базе SQLite."""
        storage = SQLiteStorage()
        self.docs = DocumentService(storage)
        self.index = IndexService(storage)
        self.search = SearchService(storage)

    def demo(self) -> None:
        """Импортирует два примера из пакета в текущую коллекцию."""
        # Путь от файла модуля позволяет запускать demo из любой рабочей папки.
        for name in ("A.txt", "B.txt"):
            self.docs.import_file(Path(__file__).parent / "demo" / name)
