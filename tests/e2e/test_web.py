from pathlib import Path

from .conftest import server


def test_forms(tmp_path: Path) -> None:
    """Проверяет формы поиска, загрузки, замены и удаления на работающем сайте."""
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
        # После неудачной замены и документ, и фрагмент должны показывать
        # прежний текст с экранированными HTML-тегами.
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


def test_web_invalid_input(tmp_path: Path) -> None:
    """Проверяет коды ошибок и сохранность коллекции после неверных запросов."""
    with server(tmp_path) as web:
        web.post("/demo").raise_for_status()
        # Ошибку ввода (400) отличаем от обращения к отсутствующему документу (404).
        for response, code, message in [
            (
                web.post("/search", data={"query": "python", "mode": "XOR"}),
                400,
                "Выберите режим",
            ),
            (web.post("/upload"), 400, "выберите файл"),
            (web.get("/documents/abc"), 400, "Проверьте ID"),
            (web.get("/documents/0"), 400, "Недопустимый ID"),
            (web.post(f"/documents/{2**63}/delete"), 400, "Недопустимый ID"),
            (web.post("/documents/99/delete"), 404, "Документ не найден"),
            (
                web.post(
                    "/upload", data={"doc_id": "99"}, files={"file": ("X.txt", b"rust")}
                ),
                404,
                "Документ не найден",
            ),
        ]:
            assert response.status_code == code, response.request.url
            assert message in response.text and "Traceback" not in response.text
        assert "Найдено: 2" in web.post("/search", data={"query": "python"}).text
        assert "Найдено: 0" in web.post("/search", data={"query": "rust"}).text
