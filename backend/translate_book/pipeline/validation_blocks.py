from __future__ import annotations

import inspect
import time
from pathlib import Path
from typing import Any, Callable, Tuple

from bs4 import BeautifulSoup, PageElement

from translate_book.database.db import Database
from translate_book.decoration.call_time import call_time_async
from translate_book.llm.llm import LLM
from translate_book.soup.create import CreateSoup
from translate_book.string_classes.any_to_string import AnyToString
from translate_book.utils.random import get_random_id
from translate_book.write_to_file.write import Writer


s = AnyToString()
sp = CreateSoup()
l = LLM()
w = Writer()
db = Database()
block_limit = 1000
ProgressCallback = Callable[[dict[str, Any]], Any]


class ValidationBlocks:
    def __init__(self, job_id=None) -> None:
        self.job_id = job_id
        self.progress_callback: ProgressCallback | None = None
        self.file_complete_callback: ProgressCallback | None = None
        self.current_file: str | None = None
        self.completed_chunks = 0
        self.total_chunks = 0
        self.completed_files = 0
        self.total_files = 0

    def get_blocks(self, directory: Path, files: list[Path] | None = None):
        file_paths = files if files is not None else list(directory.iterdir())
        for file in file_paths:
            if file.is_file() and file.suffix.lower() in (".xhtml", ".html", ".htm"):
                path_to_file = str(file)
                print(f"Чтение файла: {file}")
                html_text = w.text_read_file(path_to_file)
                soup = sp.create_soup_lxml_html(html_text)
                blocks = sp.create_soup_block(soup)
                yield path_to_file, soup, blocks, file

    @staticmethod
    def count_chunks(path: Path) -> int:
        soup = sp.create_soup_lxml_html(w.text_read_file(str(path)))
        blocks = sp.create_soup_block(soup)
        chunks = 0
        current_length = 0
        current_count = 0
        for block in blocks:
            block_length = len(str(block))
            if current_length + block_length > block_limit and current_count:
                chunks += 1
                current_length = block_length
                current_count = 1
            else:
                current_length += block_length
                current_count += 1
        return chunks + bool(current_count)

    async def _emit_progress(self, phase: str, chunk_seconds: float | None = None) -> None:
        if self.progress_callback is None:
            return
        result = self.progress_callback(
            {
                "phase": phase,
                "current_file": self.current_file,
                "completed_chunks": self.completed_chunks,
                "total_chunks": self.total_chunks,
                "completed_files": self.completed_files,
                "total_files": self.total_files,
                "chunk_seconds": chunk_seconds,
            }
        )
        if inspect.isawaitable(result):
            await result

    async def valid_block(
        self,
        current_chunk_length: int,
        current_chunk_tags: list[Any],
        path_to_file: str,
        soup: BeautifulSoup,
        current_chunk_original_objects: list[Any],
        html_block: str,
        block: Any,
        block_len: int,
        validate: bool,
        translate_then_validate: bool = False,
    ) -> Tuple[list[Any], int, list[Any]]:
        if current_chunk_length + block_len > block_limit and current_chunk_tags:
            await self.func_block(
                current_chunk_tags,
                path_to_file,
                soup,
                current_chunk_original_objects,
                validate,
                translate_then_validate,
            )
            current_chunk_tags = [html_block]
            current_chunk_original_objects = [block]
            current_chunk_length = block_len
        else:
            current_chunk_tags.append(html_block)
            current_chunk_original_objects.append(block)
            current_chunk_length += block_len
        return current_chunk_tags, current_chunk_length, current_chunk_original_objects

    async def func_block(
        self,
        current_chunk_tags: list[Any],
        path_to_file: str,
        soup: BeautifulSoup,
        current_chunk_original_objects: list[Any],
        validate: bool,
        translate_then_validate: bool = False,
    ) -> None:
        html_to_translate = s.get_string_tags_lines(current_chunk_tags)
        key = get_random_id()
        w.numeration_html(path_to_file, soup, current_chunk_original_objects, key)
        started_at = time.perf_counter()
        await self.check_tag(
            current_chunk_original_objects,
            html_to_translate,
            path_to_file,
            key,
            validate,
            translate_then_validate,
        )
        self.completed_chunks += 1
        phase = "validating" if validate else "translating"
        await self._emit_progress(phase, time.perf_counter() - started_at)

    async def validate_chunk(
        self,
        validate: bool,
        end_text: str,
        rus_text: str | None = None,
        translate_then_validate: bool = False,
    ):
        if translate_then_validate:
            await self._emit_progress("translating")
            translated = l.llm_translate(end_text, False, raise_on_error=self.job_id is not None)
            await self._emit_progress("validating")
            res_translate = l.llm_validation(
                end_text, True, translated, raise_on_error=self.job_id is not None
            )
        elif validate:
            await self._emit_progress("validating")
            res_translate = l.llm_validation(
                end_text, validate, rus_text, raise_on_error=self.job_id is not None
            )
        else:
            await self._emit_progress("translating")
            res_translate = l.llm_translate(
                end_text, validate, raise_on_error=self.job_id is not None
            )

        mini_soup = sp.create_soup_casual_html(res_translate)
        new_tags = s.get_tags(mini_soup)
        return new_tags, mini_soup, res_translate

    async def run_db_validation(self):
        print("--- Запуск валидации переводов из БД ---")
        if await db.check_connection():
            rows = await db.db_table_output_rows()
            if not rows:
                print("Нет данных для валидации.")
                return
            for row in rows:
                key = row['id']
                end_text, rus_text = await db.params_rows_validation([row])
                _, _, res_translate = await self.validate_chunk(True, end_text, rus_text)
                await db.execute('UPDATE test SET res_translate = $1 WHERE id = $2', (res_translate, key))
            print("Валидация успешно завершена!")

    def create_string(self, eng_tags: list[Any], russia_tags: list[Any]) -> Tuple[str, str]:
        return s.get_string_tags(eng_tags), s.get_string_tags(russia_tags)

    async def valid_chunk_to_db(
        self,
        path_to_file: str,
        current_chunk_original_objects: list[Any],
        new_tags: list[PageElement],
        key: str,
        html_to_translate: str,
        validate: bool,
        translate_then_validate: bool = False,
    ) -> None:
        if len(current_chunk_original_objects) == len(new_tags):
            eng_tags, rus_tags = self.create_string(current_chunk_original_objects, new_tags)
            await db.db_table_write(eng_tags, rus_tags, path_to_file, key, self.job_id)
            return

        print("Ошибка перевода тегов:", len(current_chunk_original_objects), "vs", len(new_tags))
        for attempt in range(1, 6):
            new_tags_retry, _, _ = await self.validate_chunk(
                validate, html_to_translate, translate_then_validate=translate_then_validate
            )
            if len(current_chunk_original_objects) == len(new_tags_retry):
                eng_tags, rus_tags = self.create_string(current_chunk_original_objects, new_tags_retry)
                await db.db_table_write(eng_tags, rus_tags, path_to_file, key, self.job_id)
                print(f"Перевел/Провалидировал удачно с {attempt} попытки")
                return
        if self.job_id is not None:
            raise RuntimeError(f"Не удалось сохранить структуру HTML в файле {path_to_file}")
        w.replace_html(path_to_file, html_to_translate, key)

    @call_time_async
    async def check_tag(
        self,
        current_chunk_original_objects,
        html_to_translate,
        path_to_file,
        key,
        validate,
        translate_then_validate=False,
    ):
        new_tags, _, _ = await self.validate_chunk(
            validate, html_to_translate, translate_then_validate=translate_then_validate
        )
        await self.valid_chunk_to_db(
            path_to_file,
            current_chunk_original_objects,
            new_tags,
            key,
            html_to_translate,
            validate,
            translate_then_validate,
        )

    @call_time_async
    async def iter_step_from_book(
        self,
        directory: Path,
        validate: bool,
        *,
        files: list[Path] | None = None,
        translate_then_validate: bool = False,
        progress_callback: ProgressCallback | None = None,
        file_complete_callback: ProgressCallback | None = None,
        total_chunks: int | None = None,
        completed_chunks: int = 0,
        total_files: int | None = None,
        completed_files: int = 0,
    ) -> None:
        self.progress_callback = progress_callback
        self.file_complete_callback = file_complete_callback
        selected_files = files if files is not None else list(directory.iterdir())
        selected_files = [
            path for path in selected_files
            if path.is_file() and path.suffix.lower() in (".xhtml", ".html", ".htm")
        ]
        self.total_files = total_files if total_files is not None else len(selected_files) + completed_files
        self.completed_files = completed_files
        self.total_chunks = total_chunks if total_chunks is not None else sum(
            self.count_chunks(path) for path in selected_files
        ) + completed_chunks
        self.completed_chunks = completed_chunks

        for path_to_file, soup, blocks, file in self.get_blocks(directory, selected_files):
            self.current_file = file.relative_to(directory).as_posix()
            if self.job_id is not None:
                await db.clear_job_file_rows(self.job_id, path_to_file)
            current_chunk_tags: list[str] = []
            current_chunk_length = 0
            current_chunk_original_objects: list[Any] = []

            for block in blocks:
                html_block = str(block)
                block_len = len(html_block)
                (
                    current_chunk_tags,
                    current_chunk_length,
                    current_chunk_original_objects,
                ) = await self.valid_block(
                    current_chunk_length,
                    current_chunk_tags,
                    path_to_file,
                    soup,
                    current_chunk_original_objects,
                    html_block,
                    block,
                    block_len,
                    validate,
                    translate_then_validate,
                )

            if current_chunk_tags:
                await self.func_block(
                    current_chunk_tags,
                    path_to_file,
                    soup,
                    current_chunk_original_objects,
                    validate,
                    translate_then_validate,
                )

            if self.job_id is not None:
                await db.db_table_output(self.job_id, path_to_file)
            self.completed_files += 1
            print(f"Файл {file.name} успешно обработан!")
            if self.file_complete_callback is not None:
                result = self.file_complete_callback(
                    {
                        "relative_path": self.current_file,
                        "completed_files": self.completed_files,
                        "total_files": self.total_files,
                        "completed_chunks": self.completed_chunks,
                        "total_chunks": self.total_chunks,
                    }
                )
                if inspect.isawaitable(result):
                    await result
