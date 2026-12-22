import socket
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import httpx
import pytest


@pytest.fixture(autouse=True)
def isolated(db_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Направляет CLI и веб-сервер в отдельную базу для каждого теста."""
    monkeypatch.setenv("MINISEARCH_DB", str(db_path))


@contextmanager
def server(folder: Path) -> Iterator[httpx.Client]:
    """Запускает локальный сервер, выдаёт HTTP-клиент и завершает процесс после теста."""
    with socket.socket() as sock:
        # Порт 0 просит систему подобрать свободный порт для этого запуска.
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    process = subprocess.Popen(["minisearch", "serve", "--port", str(port)], cwd=folder)
    try:
        with httpx.Client(
            base_url=f"http://127.0.0.1:{port}",
            timeout=5,
            follow_redirects=True,
            trust_env=False,
        ) as client:
            # Процесс уже создан, но сайт может ещё не принимать запросы.
            # Ждём успешного ответа, пока сервер работает и есть попытки.
            for _ in range(100):
                assert process.poll() is None
                try:
                    client.get("/").raise_for_status()
                    break
                except httpx.ConnectError:
                    time.sleep(0.1)
            else:
                pytest.fail("Сервер не запустился")
            yield client
    finally:
        # Даже при падении теста останавливаем сервер. Если он не завершится
        # за отведённое время, принудительно завершим процесс.
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
