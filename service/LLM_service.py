import os

from langchain_google_genai import ChatGoogleGenerativeAI
from enums import ModelEnum
from dotenv import load_dotenv
from langchain_ollama import ChatOllama

load_dotenv()

class LLMService:

    _llm = None

    @classmethod
    def get_llm(cls):
        if cls._llm is None:
            provider = os.getenv("LLM_PROVIDER", "ollama").lower()
            if provider == "ollama":
                cls._llm = ChatOllama(
                    model="phi3",
                    temperature=0,
                    format="json",
                    num_ctx=2048,
                    num_predict=512
                )
            elif provider == "gemini":
                cls._llm = ChatGoogleGenerativeAI(
                    model=ModelEnum.Google_Gemini_3_Flash_Preview.value
                )
            else:
                raise ValueError(
                    f"Unsupported LLM_PROVIDER '{provider}'. Use 'ollama' or 'gemini'."
                )
        return cls._llm