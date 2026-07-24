import os
from dotenv import load_dotenv
from langchain_core.messages import AIMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableSerializable
from langchain_openai import ChatOpenAI
from typing import Any
load_dotenv()

class LLM:
    def __init__(self):
        self.url_llm = os.getenv("LLM_BASE_URL","http://localhost:8082/v1")
        self.url_llm_small = os.getenv("LLM_BASE_URL_SMALL", "http://localhost:8081/v1")

        with open('llm/prompt/main.txt', 'r') as f:
            self.prompt_main = f.read()

        with open('llm/prompt/small.txt', 'r') as f:
            self.prompt_small = f.read()

        with open('llm/prompt/user_main.txt', 'r') as f:
            self.prompt_user_main = f.read()

        with open('llm/prompt/user_small.txt', 'r') as f:
            self.prompt_user_small = f.read()

        self.llm = ChatOpenAI(
            base_url=self.url_llm,
            api_key="Gemma-4",
            model="Gemma-4-E4B",
            max_tokens=1000,
            temperature=0.1,
            presence_penalty=0.0,
            frequency_penalty=0.0,
            top_p=0.9
        )
        self.small_llm = ChatOpenAI(
            base_url=self.url_llm_small,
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
    # Динамически выбираю промт для llm
    def prompt_create(self, validate: bool) -> ChatPromptTemplate:
        if not validate:
            prompt = ChatPromptTemplate.from_messages([
            ("system",self.prompt_main),
            ("user", self.prompt_user_main),
            ])
            return self.prompt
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
            model = self.small_llm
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

    # очищаю content от стоп тега и мусора
    def clear_content(self, content: str) -> str:
        cleared_content = content.replace("<ru_html>", "").strip()
        return cleared_content
