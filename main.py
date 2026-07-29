import argparse
import asyncio
from pathlib import Path
from translate_book.database.db import Database
from translate_book.pipeline.validation_blocks import ValidationBlocks
from translate_book.time_expenditure.reed_file import Reeder

parser = argparse.ArgumentParser(description="Пайплайн перевода и валидации книг")

parser.add_argument(
    "action",
    choices=["translate", "validation","save","time"],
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
    vb = ValidationBlocks()
    r = Reeder()
    if not directory.exists():
        print(f"Ошибка: Директория '{directory}' не найдена!")
        exit(1)
    if args.action == "translate":
        print("Запускаю процесс перевода книги...")
        validate = False
        asyncio.run(vb.iter_step_from_book(directory,validate))

    elif args.action == "validation":
        validate = True
        print("Запускаю процесс валидации...")
        asyncio.run(vb.run_db_validation())

    elif args.action == "save":
        print("Сохраняю результат...")
        asyncio.run(db.db_table_output())

    elif args.action == "time":
        print("Сохраняю результат...")
        r.timing(directory)
