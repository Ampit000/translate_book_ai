from pathlib import Path

directory = Path("book/test/")
#count symbol in directory
def read(directory):
    cnt = 0
    for file in directory.iterdir():
        if file.is_file() and (file.suffix == ".xhtml" or file.suffix == ".html"):
            content = file.read_text(encoding="utf-8")
            cnt += len(content)
            print(f"в {file.name} {len(content)} символа")
    print(f"По пути {directory} лежит {cnt} символов")

#del empty line in file
def read_line(directory):
    cnt = 0
    for file in directory.iterdir():
        if file.is_file() and (file.suffix == ".xhtml" or file.suffix == ".html"):
            with open(file, "r", encoding="utf-8") as f:
                lines = f.readlines()
            empty_lines =[]
            for line in lines:
                if not line.strip():
                    cnt+=1
                else:
                    empty_lines.append(line)
            if len(lines) != len(empty_lines):
                with open(file, "w", encoding="utf-8") as f:
                    f.writelines(empty_lines)
    print(f"Удалено пустых строк:{cnt}")


if __name__ == "__main__":
    read_line(directory)