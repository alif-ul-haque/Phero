"""Language model clients and what happens when they fail (buildplan §4.6)."""

from __future__ import annotations

import json
from collections.abc import Callable

import httpx
import pytest

from phero.application.ports.assistant import LlmPrompt, LlmResult, LlmUnavailableError
from phero.config import Settings
from phero.infrastructure.ai.models import open_embedder, open_llm
from phero.infrastructure.ai.models.llm import (
    GeminiClient,
    ModelCallError,
    OllamaClient,
    ResilientLlm,
    cache_key,
)

PROMPT = LlmPrompt("system", "user", schema={"type": "object"})


def transport(handler: Callable[[httpx.Request], httpx.Response]) -> httpx.MockTransport:
    return httpx.MockTransport(handler)


async def test_gemini_request_and_answer() -> None:
    seen: list[httpx.Request] = []

    def reply(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        parts = [{"text": "thinking", "thought": True}, {"text": "Hello"}]
        return httpx.Response(
            200, json={"candidates": [{"content": {"parts": parts}, "finishReason": "STOP"}]}
        )

    client = GeminiClient(api_key="key-1", model="flash", transport=transport(reply))
    assert await client.call(PROMPT) == "Hello"
    assert seen[0].headers["x-goog-api-key"] == "key-1"
    assert "key-1" not in str(seen[0].url)
    body = json.loads(seen[0].content)
    assert body["generationConfig"]["responseJsonSchema"] == {"type": "object"}


@pytest.mark.parametrize(
    ("model", "thinking", "extra"),
    [("gemini-3.8-flash", {"thinkingLevel": "low"}, 4096), ("gemini-2.5-flash-lite", None, 0)],
)
async def test_gemini_has_room_to_think(
    model: str, thinking: dict[str, str] | None, extra: int
) -> None:
    configs: list[dict[str, object]] = []

    def reply(request: httpx.Request) -> httpx.Response:
        configs.append(json.loads(request.content)["generationConfig"])
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "Hi"}]}}]})

    client = GeminiClient(api_key="k", model=model, transport=transport(reply))
    assert await client.call(PROMPT) == "Hi"
    assert configs[0].get("thinkingConfig") == thinking
    assert configs[0]["maxOutputTokens"] == PROMPT.max_tokens + extra


@pytest.mark.parametrize(
    ("response", "retry"),
    [
        (httpx.Response(429), True),
        (httpx.Response(503), True),
        (httpx.Response(400), False),
        (httpx.Response(403), False),
        (httpx.Response(200, text="<html>"), True),
        (httpx.Response(200, json={"promptFeedback": {"blockReason": "SAFETY"}}), False),
        (
            httpx.Response(
                200,
                json={
                    "candidates": [
                        {"content": {"parts": [{"text": "Hal"}]}, "finishReason": "MAX_TOKENS"}
                    ]
                },
            ),
            False,
        ),
    ],
)
async def test_gemini_failures(response: httpx.Response, retry: bool) -> None:
    client = GeminiClient(api_key="k", model="m", transport=transport(lambda _: response))
    with pytest.raises(ModelCallError) as error:
        await client.call(PROMPT)
    assert error.value.retry is retry


async def test_ollama_request_and_answer() -> None:
    def reply(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert request.url.path == "/api/chat"
        assert body["format"] == {"type": "object"}
        assert body["stream"] is False
        return httpx.Response(200, json={"message": {"content": "Hi"}})

    client = OllamaClient(base_url="http://ollama/", model="qwen", transport=transport(reply))
    assert await client.call(PROMPT) == "Hi"


class Client:
    """A model that fails as often as told, then answers."""

    def __init__(self, model: str, *, failures: int = 0, retry: bool = True) -> None:
        self.model = model
        self.failures = failures
        self.retry = retry
        self.calls = 0

    async def call(self, prompt: LlmPrompt) -> str:
        self.calls += 1
        if self.calls <= self.failures:
            raise ModelCallError("HTTP 503", retry=self.retry)
        return f"{self.model} says hi"


class Memory:
    def __init__(self) -> None:
        self.rows: dict[str, LlmResult] = {}

    async def get(self, key: str) -> LlmResult | None:
        return self.rows.get(key)

    async def put(self, key: str, result: LlmResult) -> None:
        self.rows[key] = result


async def no_wait(_: float) -> None:
    return None


async def test_a_short_failure_is_repaired_by_a_retry() -> None:
    first, second = Client("a", failures=2), Client("b")
    result = await ResilientLlm([first, second], sleep=no_wait).generate(PROMPT)
    assert (result.model, first.calls, second.calls) == ("a", 3, 0)


async def test_the_next_model_takes_over_at_once_when_a_retry_is_useless() -> None:
    first, second = Client("a", failures=9, retry=False), Client("b")
    result = await ResilientLlm([first, second], sleep=no_wait).generate(PROMPT)
    assert (result.model, first.calls) == ("b", 1)


async def test_a_model_that_keeps_failing_gets_a_break() -> None:
    clock = [0.0]
    first, second = Client("a", failures=3, retry=False), Client("b")
    llm = ResilientLlm([first, second], sleep=no_wait, now=lambda: clock[0])
    for _ in range(5):
        assert (await llm.generate(PROMPT)).model == "b"
    assert first.calls == 3

    clock[0] = 61.0
    assert (await llm.generate(PROMPT)).model == "a"


async def test_nobody_waits_twice_for_an_overloaded_model() -> None:
    clock = [0.0]

    class Slow(Client):
        async def call(self, prompt: LlmPrompt) -> str:
            clock[0] += 16.0
            return await super().call(prompt)

    first, second = Slow("a", failures=1), Client("b")
    llm = ResilientLlm([first, second], sleep=no_wait, now=lambda: clock[0])
    for _ in range(3):
        assert (await llm.generate(PROMPT)).model == "b"
    assert first.calls == 1

    clock[0] += 61.0
    assert (await llm.generate(PROMPT)).model == "a"


async def test_stored_answers_are_used_only_for_the_same_prompt() -> None:
    memory = Memory()
    await ResilientLlm([Client("a")], cache=memory).generate(PROMPT)

    offline = ResilientLlm([], cache=memory, cache_models=["a"])
    assert await offline.generate(PROMPT) == LlmResult("a says hi", "a")
    with pytest.raises(LlmUnavailableError):
        await offline.generate(LlmPrompt("system", "another question"))
    assert cache_key("a", PROMPT) != cache_key("b", PROMPT)


async def test_a_repeated_question_does_not_ask_the_main_model_again() -> None:
    memory, main, other = Memory(), Client("main"), Client("other")
    llm = ResilientLlm([main, other], cache=memory)
    assert await llm.generate(PROMPT) == await llm.generate(PROMPT)
    assert (main.calls, other.calls) == (1, 0)


async def test_a_stored_answer_of_a_backup_does_not_replace_the_main_model() -> None:
    memory, main = Memory(), Client("main")
    memory.rows[cache_key("other", PROMPT)] = LlmResult("weaker", "other")
    llm = ResilientLlm([main], cache=memory, cache_models=["other"])
    assert (await llm.generate(PROMPT)).model == "main"


async def test_the_second_gemini_model_uses_the_same_key() -> None:
    settings = Settings(
        llm_provider="gemini", gemini_api_key="k", llm_model="a", llm_model_backup="b"
    )
    llm = open_llm(settings, Memory())
    assert isinstance(llm, ResilientLlm)
    assert [client.model for client, _ in llm._clients] == ["a", "b", settings.ollama_model]


async def test_a_broken_store_never_stops_an_answer() -> None:
    class Broken:
        async def get(self, key: str) -> LlmResult | None:
            raise ConnectionError

        async def put(self, key: str, result: LlmResult) -> None:
            raise ConnectionError

    assert (await ResilientLlm([Client("a")], cache=Broken()).generate(PROMPT)).model == "a"
    with pytest.raises(LlmUnavailableError):
        await ResilientLlm([], cache=Broken(), cache_models=["a"]).generate(PROMPT)


async def test_the_provider_cache_calls_no_language_model() -> None:
    settings = Settings(llm_provider="cache", models_dir="does-not-exist")
    with pytest.raises(LlmUnavailableError):
        await open_llm(settings, Memory()).generate(PROMPT)
    assert open_embedder(settings) is None
