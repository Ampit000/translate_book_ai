from translate_book_directory.database.db import Database
from translate_book_directory.decoration.call_time import call_time_async
from translate_book_directory.kafka_directory.consumer import Consumer
from translate_book_directory.llm.llm import LLM
from translate_book_directory.soup.create import CreateSoup
from translate_book_directory.string_classes.any_to_string import AnyToString
from translate_book_directory.utils.random import get_random_id
from translate_book_directory.write_to_file.write import Writer

c = Consumer()
s = AnyToString()
sp = CreateSoup()
l = LLM()
w = Writer()
db = Database()
block_limit = 1500


@call_time_async
async def check_tag(current_chunk_original_objects,html_to_translate,path_to_file,key,validate):
    if validate:
        res_translate = l.llm_validation(html_to_translate, validate)
    else:
        res_translate = l.llm_translate(html_to_translate,validate)
    mini_soup = sp.create_soup_casual_html(res_translate)
    new_tags = s.get_tags(mini_soup)

    if len(current_chunk_original_objects) == len(new_tags):
        eng_tags = s.get_string_tags(current_chunk_original_objects)
        rus_tags = s.get_string_tags(new_tags)
        await db.db_table_write(eng_tags, rus_tags, path_to_file, key)
    else:
        print("Ошибка перервода тегов", len(current_chunk_original_objects), len(new_tags))
        cnt = 1
        while cnt <= 5:
            res_translate = l.llm_translate(html_to_translate, validate)
            mini_soup = sp.create_soup_casual_html(res_translate)
            new_tags = s.get_tags(mini_soup)
            if len(current_chunk_original_objects) == len(new_tags):
                eng_tags = s.get_string_tags(current_chunk_original_objects)
                rus_tags = s.get_string_tags(new_tags)
                await db.db_table_write(eng_tags, rus_tags, path_to_file, key)
                print(f"перевел удачно с {cnt} попытки")
                break
            else:
                cnt += 1
                if cnt == 5:
                    print(f"Не смог перевести: \n{html_to_translate}")
                    w.replace_html(path_to_file, html_to_translate, key)

@call_time_async
async def iter_step_from_book(directory,validate):
    for file in directory.iterdir():
        current_chunk_tags = []
        current_chunk_length = 0
        current_chunk_original_objects = []
        if file.is_file() and (file.suffix == ".xhtml" or file.suffix == ".html"):
            path_to_file = str(file)
            print(file)
            html_text = w.text_read_file(path_to_file)
            soup = sp.create_soup_lxml_html(html_text)
            blocks = sp.create_soup_block(soup)
            for block in blocks:
                html_block = str(block)
                block_len = len(html_block)
                if current_chunk_length + block_len > block_limit:
                    print(f"Отправляю на перевод {current_chunk_length} символов")
                    html_to_translate = s.get_string_tags_lines(current_chunk_tags)
                    key = get_random_id()
                    w.numeration_html(path_to_file,soup,current_chunk_original_objects,key)
                    await check_tag(current_chunk_original_objects,html_to_translate,path_to_file,key)

                    current_chunk_tags = [html_block]
                    current_chunk_original_objects = [block]
                    current_chunk_length = block_len

                else:
                    current_chunk_tags.append(html_block)
                    current_chunk_original_objects.append(block)
                    current_chunk_length += block_len

            if current_chunk_tags:
                html_to_translate = s.get_string_tags_lines(current_chunk_tags)
                key = get_random_id()
                w.numeration_html(path_to_file,soup,current_chunk_original_objects,key)
                await check_tag(current_chunk_original_objects,html_to_translate,path_to_file,key)
            print(f"Файл {file.name} успешно переведен и сохранен!")
