import time
import asyncio

def call_time_async(func):
    async def wrapper(*args, **kwargs):
        start = time.perf_counter()
        result = await func(*args, **kwargs)
        end = time.perf_counter()
        print(f"--- Ответ получен за {end - start:.2f} секунд ---")
        return result
    return wrapper

def call_time(func):
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        result = func(*args, **kwargs)
        end = time.perf_counter()
        print(f"--- Ответ получен за {end - start:.2f} секунд ---")
        return result
    return wrapper