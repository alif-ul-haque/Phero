"""Ask each language model of the EPR assistant one short question, the main one first.

Usage, from backend/ (it reads backend/.env):  .venv/Scripts/python ../infra/scripts/check_llm.py
On Linux and macOS: .venv/bin/python. The API key is never printed.
"""

from __future__ import annotations

import asyncio
import time

from phero.application.ports.assistant import LlmPrompt
from phero.config import Settings
from phero.infrastructure.ai.models import open_gemini
from phero.infrastructure.ai.models.llm import ModelCallError, ModelClient, OllamaClient

PROMPT = LlmPrompt("Answer with one word.", "What is the capital of Bangladesh?")
HINTS = {
    "HTTP 400": "the key is wrong. Copy it again into backend/.env",
    "closed 1007": "the key is wrong. Copy it again into backend/.env",
    "HTTP 403": "this key may not use the model. Make a new key",
    "HTTP 404": "this model name does not exist. For Ollama, compare it with: ollama list",
    "HTTP 429": "the free limit is used up. Wait a minute, or use another key",
    "HTTP 503": "Google is overloaded. Try again, or choose another LLM_MODEL",
    "ConnectError": "not reachable. Check the internet, or start Ollama",
    "TimeoutError": "too slow. Try again, or let LLM_MODEL_BACKUP answer",
    "ReadTimeout": "too slow. Try again, the first answer takes longer",
}


async def check(name: str, client: ModelClient) -> None:
    start = time.perf_counter()
    try:
        answer = (await client.call(PROMPT)).strip()
    except ModelCallError as error:
        print(f"[NO] {name}, {client.model}: {error.reason}. {HINTS.get(error.reason, '')}")
    else:
        print(f"[OK] {name}, {client.model}: {answer} ({time.perf_counter() - start:.1f} s)")


async def main() -> None:
    s = Settings()
    print(f"LLM_PROVIDER={s.llm_provider}")
    if s.gemini_api_key:
        if "," in s.gemini_api_key:
            print("[NO] GEMINI_API_KEY holds more than one key. Keep only one")
        for model in s.gemini_models:
            await check("Gemini", open_gemini(s.gemini_api_key, model, s.llm_timeout_s))
    else:
        print("[NO] Gemini: GEMINI_API_KEY is empty in backend/.env")
    await check("Ollama", OllamaClient(base_url=s.ollama_url, model=s.ollama_model, timeout_s=90))


asyncio.run(main())
