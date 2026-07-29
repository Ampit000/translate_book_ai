import os
import asyncio
import asyncpg
from asyncpg import Record
from dotenv import load_dotenv
from typing import Any, Sequence, Coroutine

from translate_book.write_to_file.write import Writer

load_dotenv()

w = Writer()
class Database:
    def __init__(self) -> None:
        self.connection_kwargs = {
            "host": os.getenv("POSTGRES_HOST", "localhost"),
            "port": int(os.getenv("POSTGRES_PORT", "5432")),  # Порт должен быть числом
            "database": os.getenv("POSTGRES_DB","mydatabase"),
            "user": os.getenv("POSTGRES_USER", "myuser"),
            "password": os.getenv("POSTGRES_PASSWORD","mypassword"),
        }
        self.pool: asyncpg.Pool | None = None
        # Блокировка для безопасного создания пула в конкурентной среде
        self._lock = asyncio.Lock()

    async def _get_pool(self) -> asyncpg.Pool:
        """Внутренний метод: возвращает пул или создает его, если он еще не готов."""
        if self.pool is not None:
            return self.pool

        # Используем lock, чтобы параллельные запросы не создали пул дважды
        async with self._lock:
            # Повторная проверка внутри лока (double-checked locking)
            if self.pool is None:
                self.pool = await asyncpg.create_pool(
                    **self.connection_kwargs,
                    min_size=1,
                    max_size=10
                )
            return self.pool

    async def check_connection(self) -> bool:
        try:
            pool = await self._get_pool()
            await pool.fetchval("SELECT 1")
            print("Подключение к БД успешно установлено!")
            return True
        except Exception as e:
            print(f"Ошибка при подключении к БД: {e}")
            return False

    async def close(self) -> None:
        """Закрывает пул соединений при завершении приложения."""
        async with self._lock:
            if self.pool is not None:
                await self.pool.close()
                self.pool = None

    async def fetch_all(self, query: str, params: Sequence[Any] | None = None) -> list[asyncpg.Record]:
        """Получает все строки из БД. Пул создается автоматически при вызове."""
        pool = await self._get_pool()
        args = params if params is not None else []
        return await pool.fetch(query, *args)

    async def execute(self, query: str, params: Sequence[Any] | None = None) -> str:
        """Выполняет INSERT / UPDATE / DELETE. Пул создается автоматически при вызове."""
        pool = await self._get_pool()
        args = params if params is not None else []
        return await pool.execute(query, *args)

    async def db_table_write(self,html_to_translate, res_translate, path_to_file, key):
        db = Database()
        try:
            if await db.check_connection():
                await db.execute('''CREATE TABLE IF NOT EXISTS test
                (id VARCHAR(16) PRIMARY KEY,
                    tag_to_translate TEXT,
                    res_translate TEXT,
                    path_to_file TEXT,
                    condition_row BOOLEAN DEFAULT False)''')

                await db.execute('''INSERT INTO test (id, tag_to_translate, res_translate, path_to_file)
                              VALUES ($1, $2, $3, $4)''',
                           (key,
                            html_to_translate,
                            res_translate,
                            path_to_file))
                print(f"Положил сообщение в бд")
        except Exception as e:
            print(f"Ошибка подключения к бд:{e}")

    async def db_table_output_rows(self)-> Coroutine[Any, Any, list[Record] | None]:
        db = Database()
        if await db.check_connection():
            try:
                print("Ожидаю новых записей в бд")
                rows = await db.fetch_all('''SELECT *
                                             FROM test''')
                if rows:
                    return rows
            except Exception as e:
                print(f"Ошибка подключения к бд:{e}")
                await asyncio.sleep(2)

    async def params_rows_validation(self,rows: Coroutine):
        for row in rows:
            rus_text = row['res_translate']
            end_text = row['tag_to_translate']
            return end_text,rus_text



    async def db_table_output(self) -> bool:
        if await self.check_connection():
            try:
                print("Ожидаю новых записей в бд")
                rows = await self.fetch_all('''SELECT *
                                             FROM test
                                             WHERE condition_row = FALSE
                                          ''')
                for row in rows:
                    print("Новая запись в бд!")
                    res_translate = row['res_translate']
                    path_to_file = row['path_to_file']
                    key = row['id']
                    w.replace_html(path_to_file, res_translate, key)
                    await self.execute('UPDATE test SET condition_row = TRUE WHERE id = $1', (key,))
                    print(f"Заменил ключ {key} в файле {path_to_file}")
                return True
            except Exception as e:
                print(f"Ошибка подключения к бд:{e}")
                await asyncio.sleep(2)
