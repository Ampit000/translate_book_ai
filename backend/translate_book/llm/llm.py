import os
from pathlib import Path
from dotenv import load_dotenv
from langchain_core.messages import AIMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableSerializable
from langchain_openai import ChatOpenAI
from typing import Any
from translate_book.string_classes.any_to_string import AnyToString

load_dotenv()

class LLM:
    def __init__(self):
        self.url_llm = os.getenv("LLM_BASE_URL","http://localhost:8082/v1")


        prompt_dir = Path(__file__).parent / "prompt"
        with open(prompt_dir / "main.txt", 'r', encoding="utf-8") as f:
            self.prompt_main = f.read()

        with open(prompt_dir / "small.txt", 'r', encoding="utf-8") as f:
            self.prompt_small = f.read()

        with open(prompt_dir / "user_main.txt", 'r', encoding="utf-8") as f:
            self.prompt_user_main = f.read()

        with open(prompt_dir / "user_small.txt", 'r', encoding="utf-8") as f:
            self.prompt_user_small = f.read()

        self.llm = ChatOpenAI(
            base_url=self.url_llm,
            api_key="Gemma-4",
            model="Gemma-4-E4B",
            max_tokens=2048,
            temperature=0.1,
            presence_penalty=0.0,
            frequency_penalty=0.0,
            top_p=0.9
        )
    # Динамически выбираю промт для llm
    def prompt_create(self, validate: bool) -> ChatPromptTemplate:
        if not validate:
            prompt = ChatPromptTemplate.from_messages([
            ("system",self.prompt_main),
            ("user", self.prompt_user_main),
            ])
            return prompt
        else:
            prompt = ChatPromptTemplate.from_messages([
                ("system", self.prompt_small),
                ("user", self.prompt_user_small),
            ])
            return prompt

    def chain_create(self,validate: bool)-> RunnableSerializable[dict[str, Any], AIMessage]:
        prompt = self.prompt_create(validate)
        if not validate:
            model = self.llm.bind(stop=["</ru_html>"])
            chain = prompt | model
        else:
            model = self.llm
            chain = prompt | model

        return chain

    # Вызываю llm и получаю ответ
    def call_to_llm(self, text_eng: str,validate: bool, text_rus: str | None = None) -> AIMessage:
        chain = self.chain_create(validate)
        if not validate:
            response = chain.invoke({
                "html_to_translate": text_eng
            })
        else:
            response = chain.invoke({
                "html_to_translate": text_eng,
                "res_translate": text_rus
            })
        return response

    def llm_validation(
        self,
        text_to_translate: str,
        validate: bool,
        text_rus: str,
        raise_on_error: bool = False,
    ):
        s = AnyToString()
        for i in range(4):
            try:
                print(f"Отправляю запрос на валидацию: {len(text_to_translate) + len(text_rus)} символов")
                response = self.call_to_llm(text_to_translate, validate, text_rus)
                response_content = response.content
                final_content = s.clear_tags(response_content)
                return final_content
            except Exception as e:
                print(f"Ошибка номер {i + 1} при обращении к llama.cpp: {e}")
                if i + 1 == 4:
                    print("Валидация не удалась")
                    if raise_on_error:
                        raise RuntimeError("Не удалось получить ответ модели для проверки перевода.") from e
                    return text_to_translate

    def llm_translate(
        self,
        text_to_translate: str,
        validate: bool,
        text_rus: str | None = None,
        raise_on_error: bool = False,
    ):
        s = AnyToString()
        for i in range(4):
            try:

                print(f"Отправляю запрос на перевод: {len(text_to_translate)} символов")
                response = self.call_to_llm(text_to_translate, validate, text_rus)
                response_content = response.content
                final_content = s.clear_tags(response_content)
                return final_content
            except Exception as e:
                print(f"Ошибка номер {i + 1} при обращении к llama.cpp: {e}")
                if i + 1 == 4:
                    print("Перевод не удался")
                    if raise_on_error:
                        raise RuntimeError("Не удалось получить ответ модели для перевода.") from e
                    return text_to_translate
