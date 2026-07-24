from decoration.call_time import call_time
from llm.llm import LLM
text_to_translate = """<div class="user-card"><h2 id="header-1">Save your settings</h2><p>Click <a href="/dashboard" class="btn-link">here</a> to apply changes immediately.</p></div>"""
text_rus = """<div class="user-card"><h2 id="header-1">Сохраните Ваши Сеттинги</h2><p>Кликните <a href="/dashboard" class="btn-link">тут</a> чтобы применить изменения немедленно.</p></div>"""
validate = True

@call_time
def llm_translate_validation(text_to_translate: str, validate: bool, text_rus: str | None=None):
    a = LLM()
    for i in range(4):
        try:
            rus_len = len(text_rus) if text_rus else 0
            print(f"Отправляю запрос на валидацию: {len(text_to_translate)+ rus_len} символов")
            response = a.call_to_llm(text_to_translate,validate, text_rus)
            response_content = response.content
            final_content = a.clear_content(response_content)
            print(final_content)
            return final_content
        except Exception as e:
            print(f"Ошибка номер {i + 1} при обращении к llama.cpp: {e}")
            if i+1 == 3:
                print("Перевод не удался")
                return text_to_translate

if __name__ == "__main__":
    llm_translate_validation(text_to_translate,validate,text_rus)
