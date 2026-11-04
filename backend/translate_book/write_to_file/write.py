from bs4 import BeautifulSoup


class Writer:

    def text_write_to_file(self,path_to_file: str, text: str) -> None:
        with open(path_to_file, "w", encoding="utf-8") as f:
            f.write(text)

    def soup_write_to_file(self,path_to_file: str, soup: BeautifulSoup) -> None:
        with open(path_to_file, "w", encoding="utf-8") as f:
            f.write(str(soup))

    def text_read_file(self,path_to_file: str) -> str:
        with open(path_to_file, "r", encoding="utf-8") as f:
            text = f.read()
        return text

    def key_to_text(self,content: str, key: str, russia_text: str) -> str:
        final_content = content.replace(key, russia_text)
        return final_content

    def numeration_html(self,path_to_file: str, soup: BeautifulSoup, current_chunk_original_objects: list, key: str) -> None:
        f = Writer()
        if not current_chunk_original_objects:
            return
        first_block = current_chunk_original_objects[0]
        first_block.replace_with(key)
        for block in current_chunk_original_objects[1:]:
            block.extract()
        f.soup_write_to_file(path_to_file, soup)

    def replace_html(self,path_to_file: str, russia_text: str, key: str) -> bool:
        f = Writer()
        content = f.text_read_file(path_to_file)
        if key in content:
            print(f"ключ {key} найден")
            clean_key = str(key).strip()
            final_content = f.key_to_text(content, clean_key, russia_text)
            f.text_write_to_file(path_to_file, final_content)
            print("файл перезаписан")
            return True
        else:
            print(f"ключ {key} НЕ найден в файле: {path_to_file}")
            return False
