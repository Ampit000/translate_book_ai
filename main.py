import argparse
import asyncio
from pathlib import Path
from iter_step_from_book import iter_step_from_book
from translate_book_directory.database.db import Database

parser = argparse.ArgumentParser(description="Пайплайн перевода и валидации книг")

parser.add_argument(
    "action",
    choices=["translate", "validation","save"],
)


parser.add_argument(
    "-d", "--directory",
    type=str,
    default="book/test"
)
args = parser.parse_args()
directory = Path(args.directory)

if __name__ == "__main__":
    db = Database()
    if not directory.exists():
        print(f"Ошибка: Директория '{directory}' не найдена!")
        exit(1)
    if args.action == "translate":
        print("Запускаю процесс перевода книги...")
        validate = False
        asyncio.run(iter_step_from_book(directory,validate))

    elif args.action == "validation":
        validate = True
        print("Запускаю процесс валидации...")
        asyncio.run(iter_step_from_book(directory,validate))

    elif args.action == "save":
        print("Сохраняю результат...")
        asyncio.run(db.db_table_output())
