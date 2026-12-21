import argparse
import logging
import sqlite3
import sys
from pathlib import Path

from .application import Application
from .models import SearchQuery


def main() -> int:
    parser = argparse.ArgumentParser(description="Поиск по локальным документам")
    parser.add_argument("--verbose", action="store_true", help="подробный журнал")
    commands = parser.add_subparsers(dest="command")
    for name, help_text in {
        "init": "подготовить базу",
        "demo": "добавить два примера",
        "list": "список документов",
        "show": "открыть документ",
        "add": "добавить файл",
        "replace": "заменить файл",
        "delete": "удалить по ID",
        "rebuild": "перестроить индекс",
        "search": "искать слова",
        "serve": "запустить сайт",
    }.items():
        sub = commands.add_parser(name, help=help_text)
        if name in ("show", "replace", "delete"):
            sub.add_argument("id", type=int)
        if name in ("add", "replace"):
            sub.add_argument("path", type=Path)
        if name == "search":
            sub.add_argument("query")
            sub.add_argument("--mode", choices=("AND", "OR"), default="AND")
        if name == "serve":
            sub.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.WARNING)
    logging.getLogger(__name__).debug("Запуск CLI")
    if not args.command:
        parser.print_help()
        return 0
    if hasattr(args, "id") and not 0 < args.id < 2**63:
        parser.error("Нужен положительный ID в диапазоне SQLite")
    if args.command == "serve" and not 1 <= args.port <= 65535:
        parser.error("Укажите порт от 1 до 65535")
    try:
        execute(Application(), args)
    except (sqlite3.Error, OSError, LookupError, ValueError) as error:
        message = "Ошибка хранилища" if isinstance(error, sqlite3.Error) else str(error)
        print(f"Ошибка: {message}", file=sys.stderr)
        return 1
    return 0


def execute(app: Application, args: argparse.Namespace) -> None:
    docs = app.docs
    match args.command:
        case "init":
            print("База готова")
        case "demo":
            app.demo()
            print("Добавлены A.txt и B.txt")
        case "list":
            for item in docs.documents():
                print(item.id, item.name)
        case "show":
            doc = docs.get(args.id)
            print(doc.id, doc.name)
            print(doc.text)
        case "add" | "replace":
            doc = docs.import_file(args.path, getattr(args, "id", None))
            print(doc.id, doc.name)
        case "delete":
            docs.delete(args.id)
            print("Документ удалён")
        case "rebuild":
            app.index.rebuild()
            print("Индекс перестроен")
        case "search":
            hits = app.search.search(SearchQuery(args.query, args.mode))
            print("Найдено:", len(hits))
            for hit in hits:
                print(hit.id, hit.name)
                print(hit.snippet)
        case "serve":
            import uvicorn

            from .web import create_app

            uvicorn.run(
                create_app(app), host="127.0.0.1", port=args.port, access_log=False
            )
