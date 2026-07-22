from kafka import KafkaConsumer
from bs4 import BeautifulSoup
from book_db import db_table_write
import asyncio

def kafka_consumer():
    print("подключаюсь к consumer")
    topic = "test_v2"
    consumer = KafkaConsumer(
        topic,
        bootstrap_servers='localhost:9092',
        auto_offset_reset='latest'
    )
    print("подключился к consumer")
    for message in consumer:
        print(f"Пришло новое сообщение")
        try:
            text = message.value.decode('utf-8')
            try:
                parts = text.split("\n===VALIDATION_SPLIT_MARKER===\n")
                if len(parts) == 4:
                    end_text = parts[0].strip()
                    rus_text = parts[1].strip()
                    # print(end_text)
                    # print("///////////////////////////////////////////////////////////////")
                    # print(rus_text)
                    path_to_file = parts[2].strip()
                    key = parts[3].strip()
                else:
                    print(f"ожидалось 4 части а len(parts)={len(parts)}")
            except Exception as e:
                print(f"ошибка распила parts: {e}")
            soup1 = BeautifulSoup(end_text, 'html.parser')
            old_tags  = [tag for tag in soup1.contents if tag.name is not None]
            from llm_services import llm_validation
            res = llm_validation(end_text, rus_text)
            print("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA")
            print(res)
            print("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA")
            soup2 = BeautifulSoup(res, 'html.parser')
            new_tags = [tag for tag in soup2.contents if tag.name is not None]

            if len(old_tags) == len(new_tags):
                print("Кладу данные в бд")
                eng_tags_str = ''.join(str(tag) for tag in old_tags)
                rus_tags_str = ''.join(str(tag) for tag in new_tags)
                asyncio.run(db_table_write(eng_tags_str, rus_tags_str, path_to_file, key))
            else:
                print("Ошибка валидации тегов", len(old_tags), len(new_tags))
                print("Валидация не прошла")
                eng_tags_str = ''.join(str(tag) for tag in old_tags)
                soup3 = BeautifulSoup(rus_text, 'html.parser')
                new_tags_rus = [tag for tag in soup3.contents if tag.name is not None]
                rus_tags_str = ''.join(str(tag) for tag in new_tags_rus)
                asyncio.run(db_table_write(eng_tags_str, rus_tags_str, path_to_file, key))
        except Exception as e:
            print(f"Ошибка consumer:{e}")


if __name__ == "__main__":
    kafka_consumer()
