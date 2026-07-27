from bs4 import BeautifulSoup, PageElement


class AnyToString:
    def validation_split_marker(self, text: str) -> list[str]:
        parts = text.split("\n===VALIDATION_SPLIT_MARKER===\n")
        return parts

    def get_tags(self, soup: BeautifulSoup)-> list[PageElement]:
        tags = [tag for tag in soup.contents if tag.name is not None]
        return tags
    def clear_tags(self, text: str)-> str:
        text = text.replace("<ru_html>", "")
        text = text.replace("</ru_html>", "")
        return text

    def get_string_tags(self, tags: list)-> str:
        tags_str = ''.join(str(tag) for tag in tags)
        return tags_str
    def get_string_tags_lines(self, tags: list)-> str:
        tags_str = "\n".join([str(t) for t in tags])
        return tags_str

    def create_massage(self, eng_tags: str, rus_tags: str, path_to_file: str, key: str)-> str:
        massage = (eng_tags + "\n===VALIDATION_SPLIT_MARKER===\n" +
         rus_tags + "\n===VALIDATION_SPLIT_MARKER===\n" +
         path_to_file + "\n===VALIDATION_SPLIT_MARKER===\n" +
         key)
        return massage