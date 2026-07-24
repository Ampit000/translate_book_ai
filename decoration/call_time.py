import time
def call_time(func):
    def wrapper(*args, **kwargs):
        Start = time.perf_counter()
        result = func(*args, **kwargs)
        End = time.perf_counter()
        print(f"--- Ответ получен за {End - Start:.2f} секунд ---")
        return result
    return wrapper