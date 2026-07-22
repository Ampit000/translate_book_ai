import os
import psycopg
from dotenv import load_dotenv
load_dotenv()



async def db_table_write(html_to_translate,res_translate,path_to_file,key):
    try:
        async with await psycopg.AsyncConnection.connect(f"host={db_host} port={db_port} dbname={db_name} user={db_user} password={db_password}") as conn:
            async with conn.cursor() as cur:
                try:
                    await cur.execute('''CREATE TABLE IF NOT EXISTS test(
                            id VARCHAR(16) PRIMARY KEY,
                            tag_to_translate TEXT,
                            res_translate TEXT,
                            path_to_file TEXT,
                            condition_row BOOLEAN DEFAULT False)''')

                    await cur.execute('''INSERT INTO test (id, tag_to_translate,res_translate,path_to_file) 
                                         VALUES (%s,%s,%s,%s)''',
                                      (key,
                                       html_to_translate,
                                       res_translate,
                                       path_to_file))
                    await conn.commit()
                    print(f"Положил сообщение в бд")
                except Exception as e:
                    print(f"Ошибка бд:{e}")
    except Exception as e:
        print(f"Ошибка подключеения к бд:{e}")

