"""Language models for the EPR assistant: Gemini, Ollama, and a chain that survives failures.

Only the question, public guideline text and totals in kg may be sent. The caller masks personal
data first (NFR-PRIV-03). Prompts and answers are never logged here.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import random
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx
import structlog

from phero.application.ports.assistant import (
    LlmCache,
    LlmPrompt,
    LlmResult,
    LlmUnavailableError,
)

_logger = structlog.get_logger(__name__)

_OLLAMA_CONTEXT = 12288
# Gemini 3 and newer think before they answer, and the thoughts count as output. Without extra room
# the answer is cut off. "low" is the least that Gemini 3.8 Flash accepts.
_THINKING_LEVEL = "low"
_THINKING_TOKENS = 4096
# Busy or broken for a moment. Every other error status would fail again in the same way.
_RETRY_STATUS = frozenset({408, 429, 500, 502, 503, 504})


class ModelCallError(Exception):
    """One call failed. `retry` says whether the same call may work a moment later."""

    def __init__(self, reason: str, *, retry: bool) -> None:
        super().__init__(reason)
        self.reason = reason
        self.retry = retry


class ModelClient(Protocol):
    """One language model. Raises `ModelCallError` and nothing else."""

    @property
    def model(self) -> str: ...

    async def call(self, prompt: LlmPrompt) -> str: ...


async def _post_json(
    url: str,
    body: dict[str, Any],
    *,
    headers: dict[str, str],
    timeout_s: float,
    transport: httpx.AsyncBaseTransport | None,
) -> Any:
    try:
        async with httpx.AsyncClient(timeout=timeout_s, transport=transport) as client:
            response = await client.post(url, json=body, headers=headers)
    except httpx.HTTPError as exc:
        # A refused connection means that nothing runs there: go to the next model at once.
        refused = isinstance(exc, httpx.ConnectError | httpx.UnsupportedProtocol)
        raise ModelCallError(type(exc).__name__, retry=not refused) from None
    if response.status_code != 200:
        status = response.status_code
        raise ModelCallError(f"HTTP {status}", retry=status in _RETRY_STATUS)
    try:
        return response.json()
    except ValueError:
        raise ModelCallError("answer is not JSON", retry=True) from None


class GeminiClient:
    """Google Gemini over its REST API."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        timeout_s: float = 20.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._timeout_s = timeout_s
        self._transport = transport

    @property
    def model(self) -> str:
        return self._model

    async def call(self, prompt: LlmPrompt) -> str:
        config: dict[str, Any] = {"temperature": 0, "maxOutputTokens": prompt.max_tokens}
        if not self._model.startswith("gemini-2"):  # Gemini 2 does not know this setting
            config["thinkingConfig"] = {"thinkingLevel": _THINKING_LEVEL}
            config["maxOutputTokens"] += _THINKING_TOKENS
        if prompt.schema is not None:
            config["responseMimeType"] = "application/json"
            config["responseJsonSchema"] = prompt.schema
        data = await _post_json(
            f"https://generativelanguage.googleapis.com/v1beta/models/{self._model}:generateContent",
            {
                "systemInstruction": {"parts": [{"text": prompt.system}]},
                "contents": [{"role": "user", "parts": [{"text": prompt.user}]}],
                "generationConfig": config,
            },
            headers={"x-goog-api-key": self._api_key},
            timeout_s=self._timeout_s,
            transport=self._transport,
        )
        try:
            candidate = data["candidates"][0]
            parts = candidate["content"]["parts"]
            text = "".join(part["text"] for part in parts if not part.get("thought"))
            finished = candidate.get("finishReason", "STOP")
        except (KeyError, IndexError, TypeError):
            raise ModelCallError("no answer, maybe blocked by a filter", retry=False) from None
        if finished != "STOP":
            raise ModelCallError(f"answer cut off: {finished}", retry=False)
        return text


class OllamaClient:
    """A model on our own computer, for demos without internet."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        timeout_s: float = 20.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout_s = timeout_s
        self._transport = transport

    @property
    def model(self) -> str:
        return self._model

    async def call(self, prompt: LlmPrompt) -> str:
        body: dict[str, Any] = {
            "model": self._model,
            "stream": False,
            "options": {
                "temperature": 0,
                "num_predict": prompt.max_tokens,
                # Ollama silently cuts a longer prompt, and Bangla needs many tokens.
                "num_ctx": _OLLAMA_CONTEXT,
            },
            "messages": [
                {"role": "system", "content": prompt.system},
                {"role": "user", "content": prompt.user},
            ],
        }
        if prompt.schema is not None:
            body["format"] = prompt.schema
        data = await _post_json(
            f"{self._base_url}/api/chat",
            body,
            headers={},
            timeout_s=self._timeout_s,
            transport=self._transport,
        )
        try:
            return str(data["message"]["content"])
        except (KeyError, TypeError):
            raise ModelCallError("no answer", retry=False) from None


@dataclass
class _Breaker:
    """Stops asking a model that keeps failing, so people do not wait for it."""

    max_failures: int
    pause_s: float
    failures: int = field(default=0, init=False)
    open_until: float = field(default=0.0, init=False)

    def is_open(self, now: float) -> bool:
        return now < self.open_until

    def failed(self, now: float) -> None:
        self.failures += 1
        if self.failures >= self.max_failures:
            self.open_until = now + self.pause_s
            self.failures = 0

    def too_slow(self, now: float) -> None:
        self.failures = 0
        self.open_until = now + self.pause_s

    def worked(self) -> None:
        self.failures = 0


class ResilientLlm:
    """Uses a stored answer of the main model, or asks each model in turn (buildplan §4.6).

    When no model answers, the stored answers of the other models are used too.
    """

    def __init__(
        self,
        clients: Sequence[ModelClient],
        *,
        cache: LlmCache | None = None,
        cache_models: Sequence[str] = (),
        retries: int = 2,
        wait_s: float = 0.5,
        breaker_failures: int = 3,
        breaker_pause_s: float = 60.0,
        slow_s: float = 5.0,
        now: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._clients = [
            (client, _Breaker(breaker_failures, breaker_pause_s)) for client in clients
        ]
        self._cache = cache
        self._cache_models = list(
            dict.fromkeys([*(client.model for client in clients), *cache_models])
        )
        self._retries = retries
        self._wait_s = wait_s
        self._slow_s = slow_s
        self._now = now
        self._sleep = sleep

    async def generate(self, prompt: LlmPrompt) -> LlmResult:
        # The same prompt gives the same answer, so asking again only costs time and quota.
        main = [client.model for client, _ in self._clients[:1]]
        if (stored := await self._recall(prompt, main)) is not None:
            return stored
        for client, breaker in self._clients:
            if breaker.is_open(self._now()):
                continue
            text = await self._ask(client, breaker, prompt)
            if text is not None:
                result = LlmResult(text=text, model=client.model)
                await self._remember(prompt, result)
                return result
        cached = await self._recall(prompt, self._cache_models)
        if cached is None:
            raise LlmUnavailableError
        return cached

    async def _ask(self, client: ModelClient, breaker: _Breaker, prompt: LlmPrompt) -> str | None:
        start = self._now()
        for attempt in range(self._retries + 1):
            try:
                text = await client.call(prompt)
            except ModelCallError as exc:
                last = not exc.retry or attempt == self._retries
                _logger.warning(
                    "llm_call_failed", model=client.model, reason=exc.reason, attempt=attempt + 1
                )
                if self._now() - start >= self._slow_s:
                    # Overloaded: a person is waiting, so the next model answers for a while.
                    breaker.too_slow(self._now())
                    return None
                if last:
                    break
                await self._sleep(self._wait_s * 2**attempt * random.uniform(0.5, 1.5))
            else:
                breaker.worked()
                return text
        breaker.failed(self._now())
        return None

    async def _remember(self, prompt: LlmPrompt, result: LlmResult) -> None:
        if self._cache is None:
            return
        try:
            await self._cache.put(cache_key(result.model, prompt), result)
        except Exception as exc:
            _logger.warning("llm_cache_write_failed", error=type(exc).__name__)

    async def _recall(self, prompt: LlmPrompt, models: Sequence[str]) -> LlmResult | None:
        if self._cache is None:
            return None
        try:
            for model in models:
                if (found := await self._cache.get(cache_key(model, prompt))) is not None:
                    return found
        except Exception as exc:
            _logger.warning("llm_cache_read_failed", error=type(exc).__name__)
        return None


def cache_key(model: str, prompt: LlmPrompt) -> str:
    """The same model with the same prompt gives the same key."""
    parts = [model, prompt.system, prompt.user, prompt.schema, prompt.max_tokens]
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()
