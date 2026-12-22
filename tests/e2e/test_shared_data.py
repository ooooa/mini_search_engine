import re
from pathlib import Path

from .conftest import server
from .test_cli import cli, run_cli


def test_exchange(tmp_path: Path) -> None:
    """Проверяет, что CLI и сайт видят изменения друг друга без перезапуска."""
    with server(tmp_path) as web:
        for name in ("A", "B"):
            cli("add", f"demo/{name}.txt")
        cli("rebuild")
        for mode, expected in (("AND", ["2"]), ("OR", ["1", "2"])):
            query = "python testing"
            body = web.post("/search", data={"query": query, "mode": mode}).text
            output = cli("search", query, "--mode", mode)
            # Из разной разметки извлекаем общую часть выдачи — ID в порядке показа.
            web_ids = re.findall(r'href="/documents/(\d+)"', body)
            cli_ids = re.findall(r"^(\d+) ", output, re.MULTILINE)
            assert web_ids == cli_ids == expected
        # Теперь меняем коллекцию через сайт и проверяем результат из терминала.
        web.post("/documents/2/delete").raise_for_status()
        assert "Найдено: 0" in cli("search", "python testing")
        assert "1 A.txt" in cli("search", "python")
        web.post("/upload", files={"file": ("C.txt", b"java")}).raise_for_status()
        assert "3 C.txt" in cli("search", "java")
        web.post(
            "/upload", data={"doc_id": "3"}, files={"file": ("C.txt", b"rust")}
        ).raise_for_status()
        assert "Найдено: 0" in cli("search", "java")
        assert "3 C.txt" in cli("search", "rust")
    # Новый процесс должен увидеть замену, сохранённую до остановки сервера.
    with server(tmp_path) as web:
        assert "rust" in web.get("/documents/3").text
        assert cli("list").splitlines() == ["1 A.txt", "3 C.txt"]


def test_database_unavailable(tmp_path: Path, db_path: Path) -> None:
    """Каталог вместо файла БД вызывает ошибку открытия в обоих интерфейсах."""
    with server(tmp_path) as web:
        cli("demo")
        backup = db_path.rename(tmp_path / "backup.sqlite")
        db_path.mkdir()
        result = run_cli("list")
        assert result.returncode == 1 and not result.stdout
        assert "Ошибка хранилища" in result.stderr and "Traceback" not in result.stderr
        response = web.get("/documents")
        assert response.status_code == 503
        assert "открыть базу" in response.text and "Traceback" not in response.text
        # Возвращаем базу на место и проверяем восстановление без перезапуска сайта.
        db_path.rmdir()
        backup.rename(db_path)
        assert "A.txt" in web.get("/documents").text
        assert "Найдено: 2" in cli("search", "python")
