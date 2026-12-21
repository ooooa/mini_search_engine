from pathlib import Path

from .conftest import server


def test_forms(tmp_path: Path) -> None:
    with server(tmp_path) as web:
        assert 'action="/search"' in web.get("/").text
        assert 'action="/upload"' in web.get("/documents").text
        assert "A.txt" in web.post("/demo").text
        assert "B.txt" in web.post("/rebuild").text
        for query in ("python", "PYTHON!", "python python"):
            assert "Найдено: 2" in web.post("/search", data={"query": query}).text
        assert web.post("/search", data={"query": " "}).status_code == 400
        assert web.get("/documents/99").status_code == 404
        assert web.post("/upload", files={"file": ("bad.csv", b"x")}).status_code == 400
        assert (
            "C.md"
            in web.post(
                "/upload", files={"file": ("C.md", b"<script>sample</script>")}
            ).text
        )
        assert (
            web.post(
                "/upload", data={"doc_id": "3"}, files={"file": ("x.txt", b"\xff")}
            ).status_code
            == 400
        )
        for body in (
            web.get("/documents/3").text,
            web.post("/search", data={"query": "sample"}).text,
        ):
            assert "&lt;script&gt;sample" in body and "<script>" not in body
        web.post(
            "/upload", data={"doc_id": "3"}, files={"file": ("C.md", b"rust")}
        ).raise_for_status()
        assert "rust" in web.get("/documents/3").text
        assert "C.md" not in web.post("/documents/3/delete").text
        assert "Найдено: 0" in web.post("/search", data={"query": "rust"}).text
