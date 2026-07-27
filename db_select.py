from psycopg import rows

from database.db import Database
import asyncio
import time

from file_replace_functions import replace_html

db = Database()
async def db_table_output():
    if await db.check_connection():
        while True:
            try:
                print("Ожидаю новых записей в бд")
                rows = await db.fetch_all('''SELECT * FROM test
                                        WHERE condition_row = FALSE
                                        ''')
                if rows:
                    print("Новая запись в бд!")
                    row = rows[0]
                    res_translate = row['res_translate']
                    path_to_file = row['path_to_file']
                    key = row['id']
                    replace_html(path_to_file, res_translate, key)
                    await db.execute('UPDATE test SET condition_row = TRUE WHERE id = $1', (key,))
                    print(f"Заменил ключ {key} в файле {path_to_file}")
                else:
                    await asyncio.sleep(3)
            except Exception as e:
                print(f"Ошибка подключения к бд:{e}")
                await asyncio.sleep(2)


if __name__ == "__main__":
    asyncio.run(db_table_output())




