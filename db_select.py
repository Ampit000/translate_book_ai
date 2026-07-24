from database.db import Database
import asyncio
import time
html_to_translate= "123"
res_translate= "123"
path_to_file= "123"
key = "123"



async def db_table_output(html_to_translate,res_translate,path_to_file,key):
    db = Database()
    try:
        if await db.check_connection():
            await db.fetch_all('''SELECT * FROM test
                                    WHERE condition_row = FALSE
                                    LIMIT 1''')
            await db.execute('UPDATE test SET condition_row = TRUE WHERE id = $1', (key,))
            print(f"Положил сообщение в бд")
    except Exception as e:
        print(f"Ошибка подключения к бд{e}")


while True:
    asyncio.run(db_table_output(html_to_translate,res_translate,path_to_file,key))
    time.sleep(3)


