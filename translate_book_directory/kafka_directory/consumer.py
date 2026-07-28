from kafka import KafkaConsumer
import asyncio

from translate_book_directory.database.db import Database
from translate_book_directory.llm.llm import LLM
from translate_book_directory.soup.create import CreateSoup
from translate_book_directory.string_classes.any_to_string import AnyToString





class Consumer:
    def __init__(self):
        self.topic = "test_v2"
        self.consumer = KafkaConsumer(
            self.topic,
            bootstrap_servers='localhost:9092',
            auto_offset_reset='latest'
        )
    def get_consumer(self):
        consumer = self.consumer
        return consumer




    async def kafka_consumer(self):
        c = Consumer()
        s = AnyToString()
        sp = CreateSoup()
        l = LLM()
        db = Database()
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
                res = l.call_to_llm(end_text, validate, rus_text)
                soup2 = sp.create_soup_casual_html(res.content)
                new_tags = s.get_tags(soup2)
                if len(old_tags) == len(new_tags):
                    print("Кладу данные в бд")
                    eng_tags_str = s.get_string_tags(old_tags)
                    rus_tags_str = s.get_string_tags(new_tags)
                    await db.db_table_write(eng_tags_str, rus_tags_str, path_to_file, key)
                else:
                    print("Ошибка валидации тегов", len(old_tags), len(new_tags))
                    print("Валидация не прошла")
                    eng_tags_str = s.get_string_tags(old_tags)
                    soup3 = sp.create_soup_casual_html(rus_text)
                    new_tags_rus = s.get_tags(soup3)
                    rus_tags_str = s.get_string_tags(new_tags_rus)
                    await db.db_table_write(eng_tags_str, rus_tags_str, path_to_file, key)
            except Exception as e:
                print(f"Ошибка consumer:{e}")

    if __name__ == "__main__":
        asyncio.run(kafka_consumer())
