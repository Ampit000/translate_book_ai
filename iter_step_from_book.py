import time
from pathlib import Path
from book_db import rand_id
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from producer_kafka import kafka_producer
from file_replace_functions import numeration_html,replace_html
from llm_services import llm_translate
load_dotenv()


directory = Path("../book/test")

block_limit = 1500

def check_tag(current_chunk_original_objects,html_to_translate,path_to_file,key):
    res_translate = llm_translate(html_to_translate)
    mini_soup = BeautifulSoup(res_translate, 'html.parser')
    new_tags = [tag for tag in mini_soup.contents if tag.name is not None]
    if len(current_chunk_original_objects) == len(new_tags):
        eng_tags = ''.join(str(tag) for tag in current_chunk_original_objects)
        rus_tags = ''.join(str(tag) for tag in new_tags)
        massage = (eng_tags + "\n===VALIDATION_SPLIT_MARKER===\n" +
                   rus_tags + "\n===VALIDATION_SPLIT_MARKER===\n" +
                   path_to_file + "\n===VALIDATION_SPLIT_MARKER===\n" +
                   key)
        kafka_producer(massage)
    else:
        print("Ошибка перервода тегов", len(current_chunk_original_objects), len(new_tags))
        cnt = 1
        while cnt <= 5:
            res_translate = llm_translate(html_to_translate)
            mini_soup = BeautifulSoup(res_translate, 'html.parser')
            new_tags = [tag for tag in mini_soup.contents if tag.name is not None]
            if len(current_chunk_original_objects) == len(new_tags):
                eng_tags = ''.join(str(tag) for tag in current_chunk_original_objects)
                rus_tags = ''.join(str(tag)for tag in new_tags)
                massage = (eng_tags + "\n===VALIDATION_SPLIT_MARKER===\n" +
                           rus_tags + "\n===VALIDATION_SPLIT_MARKER===\n" +
                           path_to_file + "\n===VALIDATION_SPLIT_MARKER===\n" +
                           key)
                kafka_producer(massage)
                print(f"перевел удачно с {cnt} попытки")
                break
            else:
                cnt += 1
                if cnt == 5:
                    print(f"Не смог перевести: \n{html_to_translate}")
                    replace_html(path_to_file, html_to_translate, key)


def iter_step_from_book(directory):
    start_time = time.time()
    for file in directory.iterdir():
        current_chunk_tags = []
        current_chunk_length = 0
        current_chunk_original_objects = []
        if file.is_file() and (file.suffix == ".xhtml" or file.suffix == ".html"):
            path_to_file = str(file)
            print(file)
            html_text = file.read_text(encoding="utf-8")
            soup = BeautifulSoup(html_text, 'lxml')
            blocks = soup.find_all(['p', 'div', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'li'])
            for block in blocks:
                html_block = str(block)
                block_len = len(html_block)
                if current_chunk_length + block_len > block_limit:
                    html_to_translate = "\n".join([str(t) for t in current_chunk_tags])
                    key = rand_id()
                    numeration_html(path_to_file,soup,current_chunk_original_objects,key)
                    check_tag(current_chunk_original_objects,html_to_translate,path_to_file,key)

                    current_chunk_tags = [html_block]
                    current_chunk_original_objects = [block]
                    current_chunk_length = block_len

                else:
                    current_chunk_tags.append(html_block)
                    current_chunk_original_objects.append(block)
                    current_chunk_length += block_len

            if current_chunk_tags:
                key = rand_id()
                html_to_translate = "\n".join([str(t) for t in current_chunk_tags])
                numeration_html(path_to_file,soup,current_chunk_original_objects,key)
                check_tag(current_chunk_original_objects,html_to_translate,path_to_file,key)
            print(f"Файл {file.name} успешно переведен и сохранен!")
    end_time = time.time()
    print(f"<<<Всего прошло: {end_time - start_time:.2f} секунд >>>")

if __name__ == "__main__":
    iter_step_from_book(directory)