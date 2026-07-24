from bs4 import BeautifulSoup
from write_to_file.write import Write_to_file

f = Write_to_file()
def numeration_html(path_to_file: str,soup: BeautifulSoup,current_chunk_original_objects: list,key: str) -> None:
    if not current_chunk_original_objects:
        return
    first_block = current_chunk_original_objects[0]
    first_block.replace_with(key)
    for block in current_chunk_original_objects[1:]:
        block.extract()
    f.soup_write_to_file(path_to_file,soup)

def replace_html(path_to_file: str,russia_text: str,key: str) -> None:
    clean_key = str(key).strip()
    content = f.text_read_file(path_to_file)
    if clean_key in content:
        print(f"ключ {clean_key} найден")
        final_content = f.key_to_text(content,key,russia_text)
        f.text_write_to_file(path_to_file,final_content)
        print("файл перезаписан")
    else:
        print(f"ключ {clean_key} НЕ найден в файле: {path_to_file}")
        

