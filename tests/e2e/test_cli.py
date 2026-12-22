import subprocess
import sys
from pathlib import Path

import pytest

from minisearch.sqlite import SQLiteStorage


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    """Запускает minisearch и возвращает код завершения, stdout и stderr."""
    return subprocess.run(
        ["minisearch", *args], check=False, capture_output=True, text=True, timeout=5
    )


def test_help() -> None:
    """Проверяет, что справка содержит флаг --verbose и выводится без ошибок."""
    result = run_cli("--help")
    assert result.returncode == 0
    assert "--verbose" in result.stdout
    assert not result.stderr


def test_unknown_argument() -> None:
    """Проверяет, что неизвестный аргумент даёт ошибку в stderr и ненулевой код."""
    result = run_cli("--unknown")
    assert result.returncode == 2
    assert "--unknown" in result.stderr
    assert not result.stdout


def test_verbose() -> None:
    """Проверяет, что журнал запуска при --verbose попадает только в stderr."""
    result = run_cli("--verbose")
    assert result.returncode == 0
    assert "Запуск CLI" in result.stderr
    assert "Запуск CLI" not in result.stdout


def test_import(tmp_path: Path) -> None:
    """Проверяет, что импорт CLI не выводит текст и не создаёт файлы в рабочей папке."""
    result = subprocess.run(
        [sys.executable, "-c", "import minisearch.cli"],
        cwd=tmp_path,
        capture_output=True,
        check=True,
        timeout=5,
    )
    assert not result.stdout and not result.stderr
    assert not list(tmp_path.iterdir())


def cli(*args: str) -> str:
    """Возвращает вывод успешной команды, при сбое показывает текст ошибки."""
    result = run_cli(*args)
    assert result.returncode == 0, result.stderr
    return result.stdout


def test_collection(tmp_path: Path) -> None:
    """Проверяет работу с коллекцией от загрузки примеров до замены и удаления."""
    cli("init")
    cli("demo")
    # Повторный init и перестроение индекса должны сохранить оба примера.
    cli("init")
    cli("rebuild")
    assert cli("list").splitlines() == ["1 A.txt", "2 B.txt"]
    assert "Python testing" in cli("show", "2")
    assert cli("search", "python testing").splitlines()[:3] == [
        "Найдено: 1",
        "2 B.txt",
        "Python testing",
    ]
    assert "Найдено: 2" in cli("search", "python testing", "--mode", "OR")
    # Неудачная замена должна сохранить старый текст и вернуть понятную ошибку.
    result = run_cli("replace", "1", "missing.txt")
    assert result.returncode == 1 and "Файл не найден" in result.stderr
    assert not result.stdout and "Traceback" not in result.stderr
    assert "Python basics" in cli("show", "1")
    path = tmp_path / "new.md"
    path.write_text("java")
    cli("replace", "1", str(path))
    assert "1 new.md" in cli("search", "java")
    cli("delete", "2")
    assert "Найдено: 0" in cli("search", "python")
    assert path.exists()


def test_installed_examples() -> None:
    """Примеры в пакете и в репозитории должны совпадать."""
    from importlib.resources import files

    for name in ("A.txt", "B.txt"):
        source = Path("demo", name)
        packaged = files("minisearch").joinpath("demo", name)
        assert packaged.read_bytes() == source.read_bytes()


@pytest.mark.parametrize(
    ("args", "code"),
    [
        (("search", "unknown"), 0),
        (("search", "!"), 1),
        (("add", "missing.txt"), 1),
        (("show", "9"), 1),
        (("delete", "9"), 1),
        (("search", "python", "--mode", "X"), 2),
        (("show", "0"), 2),
        (("delete", "-1"), 2),
        (("show", str(2**63)), 2),
        (("show", "abc"), 2),
        (("replace", "1"), 2),
    ],
)
def test_cli_exit_codes(args: tuple[str, ...], code: int) -> None:
    """Различает успех (0), сбой операции (1) и ошибку аргументов (2)."""
    result = run_cli(*args)
    assert result.returncode == code
    if code == 0:
        assert result.stdout.strip() == "Найдено: 0"
        assert not result.stderr
    else:
        assert not result.stdout
        assert result.stderr and "Traceback" not in result.stderr


def test_restart_after_replace_and_delete(tmp_path: Path, db_path: Path) -> None:
    """Каждая команда открывает базу в новом процессе."""
    cli("demo")
    path = tmp_path / "Новая версия.md"
    path.write_text("Java java", encoding="utf-8")
    cli("replace", "1", str(path))
    cli("delete", "2")
    # Перестроение должно использовать копию из SQLite даже без исходного файла.
    path.unlink()
    cli("rebuild")
    assert cli("list").splitlines() == ["1 Новая версия.md"]
    assert cli("search", "java").splitlines() == [
        "Найдено: 1",
        "1 Новая версия.md",
        "Java java",
    ]
    assert "Найдено: 0" in cli("search", "python basics testing", "--mode", "OR")
    with SQLiteStorage(db_path).session() as db:
        assert db.postings("java") == {1: 2}
