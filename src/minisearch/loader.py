from pathlib import Path


class Loader:
    """Читает локальные файлы и содержимое будущих веб-загрузок."""

    @staticmethod
    def decode(name: str, data: bytes) -> str:
        """Проверяет расширение и декодирует текст."""
        if Path(name).suffix.lower() not in {".txt", ".md"}:
            raise ValueError("Поддерживаются только файлы TXT и MD")
        try:
            return data.decode("utf-8")
        except UnicodeDecodeError as error:
            raise ValueError("Нужен текст в кодировке UTF-8") from error

    @staticmethod
    def read(path: Path) -> str:
        """Читает файл и поясняет ошибки доступа."""
        try:
            return Loader.decode(path.name, path.read_bytes())
        except FileNotFoundError as error:
            raise FileNotFoundError("Файл не найден") from error
        except OSError as error:
            raise OSError("Не удалось прочитать файл") from error
