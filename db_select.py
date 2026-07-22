import os
import psycopg
import time
from dotenv import load_dotenv
from file_replace_functions import replace_html
load_dotenv()
db_user = os.getenv("POSTGRES_USER")
db_password = os.getenv("POSTGRES_PASSWORD")
db_name = os.getenv("POSTGRES_DB")
db_host = os.getenv("POSTGRES_HOST", "localhost")
db_port = os.getenv("POSTGRES_PORT", "5432")

def db_table_output():
    try:
        with psycopg.connect(f"host={db_host} port={db_port} dbname={db_name} user={db_user} password={db_password}") as conn:
            try:
                with conn.cursor() as cur:
                    print("достаю ключи")
                    cur.execute('''select * from test
                                WHERE condition_row = FALSE
                                LIMIT 1
                                ''')
                    rows = cur.fetchall()

                    for row in rows:
                        key = row[0]
                        eng_text = row[1]
                        russia_text = row[2]
                        path_to_file = row[3]
                        print("меняю")
                        replace_html(path_to_file,russia_text,key)
                        cur.execute('UPDATE test SET condition_row = TRUE WHERE id = %s', (key,))
                        print("записал текст")
                    conn.commit()
            except Exception as e:
                print(f"Ошибка бд:{e}")
    except Exception as e:
        print(f"Ошибка подключеения к бд:{e}")

while True:
    db_table_output()
    time.sleep(3)

