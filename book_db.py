from database.db import Database
import asyncio
html_to_translate= "123"
res_translate= "123"
path_to_file= "123"
key = "123"

async def db_table_write(html_to_translate,res_translate,path_to_file,key):
    db = Database()
    try:
        if await db.check_connection():
            await db.execute('''CREATE TABLE IF NOT EXISTS test(
                                id VARCHAR(16) PRIMARY KEY,
                                tag_to_translate TEXT,
                                res_translate TEXT,
                                path_to_file TEXT,
                                condition_row BOOLEAN DEFAULT False)''')
            await db.execute('''INSERT INTO test (id, tag_to_translate,res_translate,path_to_file) 
                                             VALUES ($1,$2,$3,$4)''',
                                          (key,
                                           html_to_translate,
                                           res_translate,
                                           path_to_file))
            print(f"Положил сообщение в бд")
    except Exception as e:
        print(f"Ошибка подключения к бд{e}")

if __name__ == "__main__":
    asyncio.run(db_table_write(html_to_translate, res_translate, path_to_file, key))





