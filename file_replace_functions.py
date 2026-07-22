def numeration_html(path_to_file,soup,current_chunk_original_objects,key):
    if not current_chunk_original_objects:
        return
    first_block = current_chunk_original_objects[0]
    first_block.replace_with(key)
    for block in current_chunk_original_objects[1:]:
        block.extract()
    with open(path_to_file, "w", encoding="utf-8") as f:
        f.write(str(soup))

def replace_html(path_to_file,russia_text,key):
    print("КОООООООООООУЧ БРАААААААААААААААААААААААААААААААААААААААТАААН")
    print(path_to_file)
    print(russia_text)
    print(key)
    print("КОООООООООООУЧ БРАААААААААААААААААААААААААААААААААААААААТАААН")
    clean_key = str(key).strip()
    with open(path_to_file, "r",encoding="utf-8") as f:
        content = f.read()
        if clean_key in content:
            print(f"ключ {clean_key} найден")
            content = content.replace(clean_key, russia_text)
            print(123, content)
            with open(path_to_file, "w",encoding="utf-8") as f:
                f.write(content)
                print("файл перезаписан")
        else:
            print(f"ключ {clean_key} НЕ найден")

