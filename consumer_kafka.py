import asyncio
from book_db import db_table_write
from kafka_directory.consumer import Consumer
from llm.llm import LLM
from soup.create import CreateSoup
from string_classes.any_to_string import AnyToString

c = Consumer()
s = AnyToString()
sp = CreateSoup()
l = LLM()

async def kafka_consumer():
    print("подключаюсь к consumer")
    topic = c.topic
    consumer = c.consumer
    print("подключился к consumer")
    for message in consumer:
        print(f"Пришло новое сообщение")
        try:
            text = message.value.decode('utf-8')
            try:
                parts = s.validation_split_marker(text)
                if len(parts) == 4:
                    end_text = parts[0].strip()
                    rus_text = parts[1].strip()
                    path_to_file = parts[2].strip()
                    key = parts[3].strip()
                else:
                    print(f"ожидалось 4 части а len(parts)={len(parts)}")

            except Exception as e:
                print(f"ошибка распила parts: {e}")
            soup1 = sp.create_soup_casual_html(end_text)
            old_tags = s.get_tags(soup1)
            validate = True
            res = l.call_to_llm(end_text,validate,rus_text)
            print("wwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwww")
            print(res.content)
            print("WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW")

            soup2 = sp.create_soup_casual_html(res.content)
            print("rrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrr")
            print(soup2)
            print("RRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRR")

            new_tags = s.get_tags(soup2)
            print("DDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDD")
            print(new_tags)
            print("DDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDD")

            if len(old_tags) == len(new_tags):
                print("Кладу данные в бд")
                eng_tags_str = s.get_string_tags(old_tags)
                rus_tags_str = s.get_string_tags(new_tags)
                await db_table_write(eng_tags_str, rus_tags_str, path_to_file, key)
            else:
                print("Ошибка валидации тегов", len(old_tags), len(new_tags))
                print("Валидация не прошла")
                eng_tags_str = s.get_string_tags(old_tags)
                soup3 = sp.create_soup_casual_html(rus_text)
                new_tags_rus = s.get_tags(soup3)
                rus_tags_str = s.get_string_tags(new_tags_rus)
                await db_table_write(eng_tags_str, rus_tags_str, path_to_file, key)
        except Exception as e:
            print(f"Ошибка consumer:{e}")

if __name__ == "__main__":
    asyncio.run(kafka_consumer())
