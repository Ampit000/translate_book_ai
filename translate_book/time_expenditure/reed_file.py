

class Reeder:

    def __init__(self):
        pass
    def read(self, directory):
        cnt = 0
        for file in directory.iterdir():
            if file.is_file() and (file.suffix == ".xhtml" or file.suffix == ".html"):
                content = file.read_text(encoding="utf-8")
                cnt += len(content)
                print(f"в {file.name} {len(content)} символа")
        print(f"По пути {directory} лежит {cnt} символов")
        return cnt

    def format_time(self,seconds):
        hours, remainder = divmod(int(seconds), 3600)
        minutes, secs = divmod(remainder, 60)
        return f"{hours:02}:{minutes:02}:{secs:02}"

    def timing(self, directory):
        cnt = self.read(directory)

        time_to_translate = cnt / 165
        time_to_validate = cnt / 21.66
        total_seconds = time_to_translate + time_to_validate

        # Выводим результат в красивом формате
        print(f"Надо времени на перевод: {self.format_time(time_to_translate)}")
        print(f"Надо времени на проверку: {self.format_time(time_to_validate)}")
        print(f"Всего: {self.format_time(total_seconds)}")



