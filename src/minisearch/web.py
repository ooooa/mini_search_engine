"""Веб-интерфейс Mini Search. Обработчики форм используют те же сервисы, что и CLI."""

import sqlite3
from pathlib import Path

from fastapi import FastAPI, Form, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, RedirectResponse
from jinja2 import Environment, FileSystemLoader

from .application import Application
from .loader import Loader
from .models import SearchQuery


def create_app(services: Application) -> FastAPI:
    """Создаёт приложение FastAPI и регистрирует страницы и обработчики форм."""
    app = FastAPI(openapi_url=None)
    # Загружаем общий шаблон один раз. autoescape экранирует HTML в именах,
    # текстах и запросах, чтобы браузер показывал их как обычный текст.
    template = Environment(
        loader=FileSystemLoader(Path(__file__).parent), autoescape=True
    ).get_template("page.html")
    docs = services.docs

    def page(section: str, status: int = 200, **context: object) -> HTMLResponse:
        """Передаёт шаблону название раздела и данные страницы, задаёт HTTP-статус."""
        return HTMLResponse(
            template.render(section=section, **context), status_code=status
        )

    def failure(request: Request, error: Exception) -> HTMLResponse:
        """Преобразует ожидаемые ошибки в HTML-страницы с подходящим кодом ответа."""
        # При сбое хранилища скрываем системные пути и подробности SQLite.
        if isinstance(error, (sqlite3.Error, OSError)):
            return page(
                "Ошибка", 503, error="Не удалось прочитать файл или открыть базу"
            )
        if isinstance(error, RequestValidationError):
            return page("Ошибка", 400, error="Проверьте ID и выберите файл")
        return page(
            "Ошибка", 404 if isinstance(error, LookupError) else 400, error=str(error)
        )

    # Один обработчик обслуживает и ошибки проверки формы в FastAPI,
    # и исключения, возникшие позже при выполнении операции.
    for kind in (
        RequestValidationError,
        ValueError,
        LookupError,
        sqlite3.Error,
        OSError,
    ):
        app.add_exception_handler(kind, failure)

    @app.get("/")
    def home() -> HTMLResponse:
        """Показывает форму поиска до первого запроса."""
        return page("Поиск")

    @app.post("/search")
    def search(query: str = Form(""), mode: str = Form("AND")) -> HTMLResponse:
        """Выполняет поиск и сохраняет введённый запрос и режим в форме."""
        hits = services.search.search(SearchQuery(query, mode))
        return page("Поиск", hits=hits, query=query, mode=mode)

    @app.get("/documents")
    def documents() -> HTMLResponse:
        """Показывает список документов и форму добавления файла."""
        return page("Документы", documents=docs.documents())

    def checked(doc_id: int) -> int:
        """Проверяет, что ID положительный и помещается в целое число SQLite."""
        if not 0 < doc_id < 2**63:
            raise ValueError("Недопустимый ID")
        return doc_id

    @app.get("/documents/{doc_id}")
    def show(doc_id: int) -> HTMLResponse:
        """Открывает сохранённый текст и формы замены и удаления документа."""
        return page("Документ", doc=docs.get(checked(doc_id)))

    @app.post("/upload")
    def upload(file: UploadFile, doc_id: int | None = Form(None)) -> RedirectResponse:
        """Добавляет файл или заменяет документ, если форма передала его ID."""
        # Из имени загрузки берём только последнюю часть пути. Содержимое
        # читаем из присланного файла, путь на компьютере пользователя не нужен.
        name = Path(file.filename or "").name
        text = Loader.decode(name, file.file.read())
        docs.save(name, text, None if doc_id is None else checked(doc_id))
        # После успешного POST код 303 отправляет браузер за списком через GET.
        # Обновление этой страницы не приведёт к повторной загрузке файла.
        return RedirectResponse("/documents", 303)

    @app.post("/documents/{doc_id}/delete")
    def delete(doc_id: int) -> RedirectResponse:
        """Удаляет документ из коллекции и возвращает браузер к списку."""
        docs.delete(checked(doc_id))
        return RedirectResponse("/documents", 303)

    @app.post("/demo")
    def demo() -> RedirectResponse:
        """Добавляет оба примера в базу, с которой работает сайт."""
        services.demo()
        return RedirectResponse("/documents", 303)

    @app.post("/rebuild")
    def rebuild() -> RedirectResponse:
        """Пересчитывает индекс по сохранённым текстам и открывает список документов."""
        services.index.rebuild()
        return RedirectResponse("/documents", 303)

    return app
