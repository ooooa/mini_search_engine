import subprocess
import sys
from pathlib import Path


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
    assert result.returncode != 0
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
    result = run_cli(*args)
    assert result.returncode == 0, result.stderr
    return result.stdout


def test_collection(tmp_path: Path) -> None:
    cli("init")
    cli("demo")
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
    for args in [
        ("search", "!"),
        ("add", "missing.txt"),
        ("show", "9"),
        ("replace", "1", "missing.txt"),
        ("delete", "9"),
        ("search", "python", "--mode", "X"),
    ]:
        result = run_cli(*args)
        assert (
            result.returncode
            and not result.stdout
            and result.stderr
            and "Traceback" not in result.stderr
        )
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
