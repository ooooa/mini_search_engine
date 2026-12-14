import argparse
import logging


def main() -> None:
    """Разбирает аргументы, настраивает журнал и выводит справку CLI."""
    parser = argparse.ArgumentParser(description="Поиск по локальным документам")
    parser.add_argument("--verbose", action="store_true", help="подробный журнал")
    args = parser.parse_args()
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO)
    logging.getLogger(__name__).debug("Запуск CLI")
    parser.print_help()
