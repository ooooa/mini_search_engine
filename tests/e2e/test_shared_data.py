import re
from pathlib import Path

from .conftest import server
from .test_cli import cli


def test_exchange(tmp_path: Path) -> None:
    with server(tmp_path) as web:
        for name in ("A", "B"):
            cli("add", f"demo/{name}.txt")
        cli("rebuild")
        for mode, expected in (("AND", ["2"]), ("OR", ["1", "2"])):
            query = "python testing"
            body = web.post("/search", data={"query": query, "mode": mode}).text
            output = cli("search", query, "--mode", mode)
            web_ids = re.findall(r'href="/documents/(\d+)"', body)
            cli_ids = re.findall(r"^(\d+) ", output, re.MULTILINE)
            assert web_ids == cli_ids == expected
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
    with server(tmp_path) as web:
        assert "rust" in web.get("/documents/3").text
        assert cli("list").splitlines() == ["1 A.txt", "3 C.txt"]
