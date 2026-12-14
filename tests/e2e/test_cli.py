import subprocess
import sys
from pathlib import Path


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["minisearch", *args], check=False, capture_output=True, text=True, timeout=5
    )


def test_help() -> None:
    result = run_cli("--help")
    assert result.returncode == 0
    assert "--verbose" in result.stdout
    assert not result.stderr


def test_unknown_argument() -> None:
    result = run_cli("--unknown")
    assert result.returncode != 0
    assert "--unknown" in result.stderr
    assert not result.stdout


def test_verbose() -> None:
    result = run_cli("--verbose")
    assert result.returncode == 0
    assert "Запуск CLI" in result.stderr
    assert "Запуск CLI" not in result.stdout


def test_import(tmp_path: Path) -> None:
    result = subprocess.run(
        [sys.executable, "-c", "import minisearch.cli"],
        cwd=tmp_path,
        capture_output=True,
        check=True,
        timeout=5,
    )
    assert not result.stdout and not result.stderr
    assert not list(tmp_path.iterdir())
