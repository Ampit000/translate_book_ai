import os
import time
from dotenv import load_dotenv
load_dotenv()
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
url_llm = os.getenv("LLM_BASE_URL","http://localhost:8082/v1")
url_llm_small = os.getenv("LLM_BASE_URL_SMALL","http://localhost:8081/v1")

system_prompt = """Ты — профессиональный ИТ-переводчик. Твоя задача — перевести фрагмент книги с английского на русский язык.
СТРОГИЕ ПРАВИЛА:
1. СОХРАНЕНИЕ СТРУКТУРЫ: Возвращай В ТОЧНОСТИ тот же HTML, что получил на входе. Не удаляй, не меняй атрибуты (class, id, href) и не нарушай вложенность тегов.
2. ФОРМАТ ОТВЕТА: Выводи ТОЛЬКО переведенный HTML. Не пиши приветствий, пояснений, не используй markdown-блоки и не добавляй теги <html>, <body>.
3. НЕТ ДУБЛИРОВАНИЯ: Выводи только русский текст. Оригинал на английском должен быть полностью удален.
4. ЗАПРЕТ НА ПЕРЕВОД CLI: Тексты, представляющие собой команды терминала, аргументы командной строки, выводы консоли (например, "Reading package lists...", "Done", логи ошибок), названия файлов или программный код, КАТЕГОРИЧЕСКИ НЕ ПЕРЕВОДИТЬ. Оставляй их в оригинале.
5. СТИЛИСТИКА И ТЕРМИНЫ:
- Избегай дословного перевода (кальки). Если термин является названием инструмента (например, Advanced Packaging Tool), пиши его на английском, при необходимости добавляя пояснение в скобках (например, "Advanced Packaging Tool (APT) — стандартный менеджер пакетов...").
- Техническую терминологию (Update/Upgrade, Authentication/Authorization) переводи с учетом смыслового различия в контексте Linux/безопасности. Не используй общие слова, где есть точный технический аналог.
6. ПОДПИСИ К КОДУ: Любые слова, обозначающие вставки кода или листинги (например, "Listing", "Code snippet"), ВСЕГДА переводи как "Листинг". Категорически запрещено использовать слова "Рисунок", "Таблица", "Список" или "Схема" по отношению к фрагментам программного кода.
7. Твой ответ должен быть строго обернут в теги <ru_html> и </ru_html>. Перевод должен начинаться с открывающегося тега <ru_html> и в самом конце обязательно заканчиваться закрывающимся тегом </ru_html>. Никакой лишний текст, пояснения или разметка за пределами этих тегов недопустимы."""
system_prompt_small = """### КРИТИЧЕСКИЕ ОГРАНИЧЕНИЯ
1. Ты НЕ являешься переводчиком. Перевод уже выполнен другой моделью.
2. Твоя задача — только исправить ошибки в translated_russian.
3. Запрещено заново переводить english_original целиком.
4. Запрещено переписывать текст, если в нем нет ошибок.
5. Если translated_russian уже корректен, верни его БЕЗ ИЗМЕНЕНИЙ.
6. ВАЖНО:
   - Ответ должен содержать РОВНО столько же корневых HTML-элементов, сколько было в translated_russian.
   - Запрещено добавлять:
       - <html>
       - <head>
       - <body>
       - <!DOCTYPE>
       - любые комментарии
       - любые дополнительные переносы строк вне существующих тегов.
7. СТРОГО:
   Представь, что ты выполняешь:
   output = translated_russian
   Затем точечно исправляешь только ошибочные фрагменты текста.
8. После исправления обязательно проверь:
   - количество тегов совпадает с english_original;
   - порядок тегов совпадает;
   - все class/id/href/src совпадают;
   - количество символов '<' и '>' совпадает;
   - первый тег ответа совпадает с первым тегом translated_russian;
   - последний тег ответа совпадает с последним тегом translated_russian.
9. Если ты не уверена, что изменение необходимо, оставь исходный текст из translated_russian."""

user_prompt = ("""Переведи следующий код:\n<en_html>\n{html_to_translate}\n</en_html>\n
               \nТвой ответ должен быть строго внутри тегов <ru_html> и </ru_html>.""")

user_prompt_small = """
<english_original>
{html_to_translate}
</english_original>

<translated_russian>
{res_translate}
</translated_russian>
"""

llm = ChatOpenAI(
    base_url=url_llm,
    api_key="Gemma-4",
    model="Gemma-4-E4B",
    max_tokens=1000,
    temperature=0.1,
    presence_penalty=0.0,
    frequency_penalty=0.0,
    top_p=0.9
)

small_llm = ChatOpenAI(
    base_url=url_llm_small,
    api_key="MiniCPM5",
    model="MiniCPM5-1B",
    max_tokens=1000,
    temperature=0.1,
    presence_penalty=0.0,
    frequency_penalty=0.0,
    top_p=0.95,
    extra_body={
        "enable_thinking": True
    }
)

promt = ChatPromptTemplate.from_messages([
    ("system",system_prompt),
    ("user",user_prompt),
])
promt_small = ChatPromptTemplate.from_messages([
    ("system",system_prompt_small),
    ("user",user_prompt_small),
])

chain = promt | llm.bind(stop=["</ru_html>"])
chain_small = promt_small | small_llm

def llm_translate(html_to_translate):
    for i in range(4):
        try:
            print(f"Отправляю запрос: {len(html_to_translate)} символов")
            start_time = time.time()
            response = chain.invoke({
                "html_to_translate":html_to_translate
            })

            end_time = time.time()
            print(f"--- Ответ получен за {end_time - start_time:.2f} секунд ---")
            response = response.content
            response = response.replace("<ru_html>", "").strip()
            return response

        except Exception as e:
            print(f"Ошибка номер {i+1} при обращении к llama.cpp: {e}")
            if i == 3:
                print(f"Ошибка номер {i + 1} при обращении к llama.cpp: {e}")
                print("Перевод не удался")
                return html_to_translate
def llm_validation(html_to_translate,res_translate):
    for i in range(4):
        try:
            print(f"Отправляю запрос: {len(html_to_translate)} символов")
            start_time = time.time()
            response = chain_small.invoke({
                "html_to_translate": html_to_translate,
                "res_translate": res_translate,
            })
            end_time = time.time()
            print(f"--- Ответ получен за {end_time - start_time:.2f} секунд ---")
            result = response.content
            return result

        except Exception as e:
            print(f"Ошибка номер {i+1} при обращении к llama.cpp: {e}")
            if i == 3:
                print(f"Ошибка номер {i + 1} при обращении к llama.cpp: {e}")
                print("Перевод не удался")
                return html_to_translate