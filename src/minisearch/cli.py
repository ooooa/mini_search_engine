"""Команда minisearch переводит аргументы терминала в вызовы сервисов."""

import argparse
import logging
import sqlite3
import sys
from pathlib import Path

from .application import Application
from .models import SearchQuery


def main() -> int:
    """Разбирает команду и возвращает код завершения для оболочки."""
    parser = argparse.ArgumentParser(description="Поиск по локальным документам")
    parser.add_argument("--verbose", action="store_true", help="подробный журнал")
    commands = parser.add_subparsers(dest="command")
    # У каждой подкоманды свой набор аргументов. Например, replace требует
    # и ID старого документа, и путь к новому файлу.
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
    # Проверяем аргументы до открытия базы. SQLite хранит ID как знаковое
    # 64-битное число. При ошибке parser.error завершает программу с кодом 2.
    if hasattr(args, "id") and not 0 < args.id < 2**63:
        parser.error("Нужен положительный ID в диапазоне SQLite")
    if args.command == "serve" and not 1 <= args.port <= 65535:
        parser.error("Укажите порт от 1 до 65535")
    try:
        execute(Application(), args)
    except (sqlite3.Error, OSError, LookupError, ValueError) as error:
        # Ошибка выполнения даёт код 1. Диагностика идёт в stderr, чтобы
        # в stdout оставался только результат команды.
        message = "Ошибка хранилища" if isinstance(error, sqlite3.Error) else str(error)
        print(f"Ошибка: {message}", file=sys.stderr)
        return 1
    return 0


def execute(app: Application, args: argparse.Namespace) -> None:
    """Вызывает выбранную операцию и выводит результат или запускает сайт."""
    docs = app.docs
    match args.command:
        # К этому моменту Application уже открыл базу и подготовил таблицы.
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
            # У add нет аргумента id, поэтому сервис получит None и создаст запись.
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
            # Загружаем веб-сервер только для serve. Адрес 127.0.0.1
            # ограничивает доступ к сайту этим компьютером.
            import uvicorn

            from .web import create_app

            uvicorn.run(
                create_app(app), host="127.0.0.1", port=args.port, access_log=False
            )
