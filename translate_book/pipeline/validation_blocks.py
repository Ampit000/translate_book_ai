import asyncio
from typing import Any, Tuple
from pathlib import Path
from bs4 import BeautifulSoup, PageElement
from translate_book.database.db import Database
from translate_book.decoration.call_time import call_time_async
from translate_book.kafka_directory.consumer import Consumer
from translate_book.llm.llm import LLM
from translate_book.soup.create import CreateSoup
from translate_book.string_classes.any_to_string import AnyToString
from translate_book.utils.random import get_random_id
from translate_book.write_to_file.write import Writer

c = Consumer()
s = AnyToString()
sp = CreateSoup()
l = LLM()
w = Writer()
db = Database()
block_limit = 1000


class ValidationBlocks:

    def get_blocks(self, directory: Path):
        for file in directory.iterdir():
            if file.is_file() and file.suffix in (".xhtml", ".html"):
                path_to_file = str(file)
                print(f"Чтение файла: {file}")
                html_text = w.text_read_file(path_to_file)
                soup = sp.create_soup_lxml_html(html_text)
                blocks = sp.create_soup_block(soup)
                yield path_to_file, soup, blocks, file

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
            validate: bool
    ) -> Tuple[list[Any], int, list[Any]]:

        if current_chunk_length + block_len > block_limit and current_chunk_tags:
            await self.func_block(current_chunk_tags, path_to_file, soup, current_chunk_original_objects, validate)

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
            validate: bool
    ):
        html_to_translate = s.get_string_tags_lines(current_chunk_tags)
        key = get_random_id()
        w.numeration_html(path_to_file, soup, current_chunk_original_objects, key)
        await self.check_tag(current_chunk_original_objects, html_to_translate, path_to_file, key, validate)

    async def validate_chunk(self, validate: bool, end_text: str, rus_text: str = None):
        if validate:
            res_translate = l.llm_validation(end_text, validate, rus_text)
        else:
            res_translate = l.llm_translate(end_text, validate)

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

                new_tags, mini_soup, res_translate = await self.validate_chunk(True, end_text, rus_text)

                await db.execute('UPDATE test SET res_translate = $1 WHERE id = $2', (res_translate,key))
            print("Валидация успешно завершена!")

    def create_string(self, eng_tags: list[Any], russia_tags: list[Any]) -> Tuple[str, str]:
        eng_tags_str = s.get_string_tags(eng_tags)
        rus_tags_str = s.get_string_tags(russia_tags)
        return eng_tags_str, rus_tags_str

    async def valid_chunk_to_db(
            self,
            path_to_file: str,
            current_chunk_original_objects: list[Any],
            new_tags: list[PageElement],
            key: str,
            html_to_translate: str,
            validate: bool
    ) -> None:
        if len(current_chunk_original_objects) == len(new_tags):
            eng_tags, rus_tags = self.create_string(current_chunk_original_objects, new_tags)
            await db.db_table_write(eng_tags, rus_tags, path_to_file, key)
        else:
            print("Ошибка перевода тегов:", len(current_chunk_original_objects), "vs", len(new_tags))
            cnt = 1
            while cnt <= 5:
                new_tags_retry, mini_soup, res_translate = await self.validate_chunk(validate, html_to_translate)

                if len(current_chunk_original_objects) == len(new_tags_retry):
                    eng_tags, rus_tags = self.create_string(current_chunk_original_objects, new_tags_retry)
                    await db.db_table_write(eng_tags, rus_tags, path_to_file, key)
                    print(f"Перевел/Провалидировал удачно с {cnt} попытки")
                    break
                else:
                    cnt += 1
                    if cnt > 5:
                        print(f"Не смог обработать: \n{html_to_translate}")
                        w.replace_html(path_to_file, html_to_translate, key)

    @call_time_async
    async def check_tag(self, current_chunk_original_objects, html_to_translate, path_to_file, key, validate):
        new_tags, mini_soup, res_translate = await self.validate_chunk(validate, html_to_translate)
        await self.valid_chunk_to_db(
            path_to_file, current_chunk_original_objects, new_tags, key, html_to_translate, validate
        )

    @call_time_async
    async def iter_step_from_book(self, directory: Path, validate: bool):

        for path_to_file, soup, blocks, file in self.get_blocks(directory):
            current_chunk_tags = []
            current_chunk_length = 0
            current_chunk_original_objects = []

            for block in blocks:
                html_block = str(block)
                block_len = len(html_block)

                (current_chunk_tags,
                 current_chunk_length,
                 current_chunk_original_objects) = await self.valid_block(
                    current_chunk_length,
                    current_chunk_tags,
                    path_to_file,
                    soup,
                    current_chunk_original_objects,
                    html_block,
                    block,
                    block_len,
                    validate
                )
            if current_chunk_tags:
                await self.func_block(current_chunk_tags, path_to_file, soup, current_chunk_original_objects, validate)
            print(f"Файл {file.name} успешно обработан!")
        # while True:
        #     i = await db.db_table_output()
        #     if i:
        #         break
        #     await asyncio.sleep(2)
