from bs4 import BeautifulSoup


class CreateSoup:
    def create_soup_casual_html(self, text: str) -> BeautifulSoup:
        soup = BeautifulSoup(text, 'html.parser')
        return soup
    def create_soup_lxml_html(self, text: str) -> BeautifulSoup:
        soup = BeautifulSoup(text, 'lxml')
        return soup
    def create_soup_block(self, soup: BeautifulSoup) -> BeautifulSoup:
        blocks = soup.find_all(['p', 'div', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'li'])
        return blocks