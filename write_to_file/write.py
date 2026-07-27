from bs4 import BeautifulSoup


class Writer:

    def text_write_to_file(self,path_to_file: str, text: str) -> None:
        print("открыл файл")
        with open(path_to_file, "w", encoding="utf-8") as f:
            f.write(text)
        print(text)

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