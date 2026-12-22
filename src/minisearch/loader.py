from pathlib import Path


class Loader:
    """Проверяет файлы из терминала и веб-формы по одним правилам."""

    @staticmethod
    def decode(name: str, data: bytes) -> str:
        """Принимает TXT и MD и преобразует байты из UTF-8 в строку."""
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
            # Читаем байты, чтобы системная кодировка не влияла на результат.
            return Loader.decode(path.name, path.read_bytes())
        except FileNotFoundError as error:
            raise FileNotFoundError("Файл не найден") from error
        except OSError as error:
            raise OSError("Не удалось прочитать файл") from error
