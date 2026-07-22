import os
import psycopg
from psycopg_pool import ConnectionPool
from typing import Any, Sequence

class Database:
    def __init__(self) -> None:
        # Собираем DSN-строку подключения
        self.conninfo = (
            f"host={os.getenv('POSTGRES_HOST', 'localhost')} "
            f"port={os.getenv('POSTGRES_PORT', '5432')} "
            f"dbname={os.getenv('POSTGRES_DB')} "
            f"user={os.getenv('POSTGRES_USER')} "
            f"password={os.getenv('POSTGRES_PASSWORD')}"
        )
        # Инициализируем пул
        self.pool = ConnectionPool(conninfo=self.conninfo, open=False)

    def open(self) -> None:
        """Открывает пул соединений при старте приложения."""
        self.pool.open()

    def close(self) -> None:
        """Закрывает пул соединений при завершении приложения."""
        self.pool.close()

    def fetch_all(self, query: str, params: Sequence[Any] | None = None) -> list[tuple[Any, ...]]:
        """
        Выполняет SELECT-запрос и возвращает все строки.
        Безопасен к SQL-инъекциям благодаря параметрам query.
        """
        with self.pool.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(query, params)
                return cursor.fetchall()

    def execute(self, query: str, params: Sequence[Any] | None = None) -> None:
        """
        Выполняет INSERT / UPDATE / DELETE с авто-коммитом транзакции.
        """
        with self.pool.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(query, params)
                conn.commit()