import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from openai import AsyncOpenAI, OpenAI

load_dotenv()

LLM_MODEL    = os.getenv("OPENROUTER_MODEL",   "deepseek/deepseek-v4-flash")
LLM_BASE_URL = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
LLM_API_KEY  = os.getenv("OPENROUTER_API_KEY",  "")


def get_async_client() -> AsyncOpenAI:
    return AsyncOpenAI(base_url=LLM_BASE_URL, api_key=LLM_API_KEY)


def get_sync_client() -> OpenAI:
    return OpenAI(base_url=LLM_BASE_URL, api_key=LLM_API_KEY)


def call_llm(system: str, user: str, max_tokens: int = 2048, temperature: float = 0.7) -> str:
    """Synchronous LLM call via LangChain ChatOpenAI — used by non-streaming agents."""
    llm = ChatOpenAI(
        model=LLM_MODEL,
        base_url=LLM_BASE_URL,
        api_key=LLM_API_KEY,
        max_tokens=max_tokens,
        temperature=temperature,
        request_timeout=300,  # 5 min per call; prevents silent hangs on slow local LLMs
    )
    response = llm.invoke([SystemMessage(content=system), HumanMessage(content=user)])
    return response.content or ""
