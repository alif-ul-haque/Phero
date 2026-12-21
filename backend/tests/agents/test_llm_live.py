"""The Gemini Live client against a small WebSocket server of our own."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from http import HTTPStatus
from typing import Any

import pytest
from websockets.asyncio.server import ServerConnection, serve
from websockets.http11 import Request, Response

from phero.application.ports.assistant import LlmPrompt
from phero.config import Settings
from phero.infrastructure.ai.models import open_gemini
from phero.infrastructure.ai.models.llm import GeminiClient, ModelCallError
from phero.infrastructure.ai.models.llm_live import GeminiLiveClient

TEXT = LlmPrompt("system", "question")
JSON = LlmPrompt("system", "question", schema={"type": "object"})


class Google:
    """Answers every question with the same messages and remembers what it received."""

    def __init__(self, *messages: dict[str, Any], close: int | None = None) -> None:
        self.messages = messages
        self.close = close
        self.received: list[dict[str, Any]] = []
        self.keys: list[str] = []
        self.paths: list[str] = []

    async def __call__(self, socket: ServerConnection) -> None:
        assert socket.request is not None
        self.keys.append(socket.request.headers["x-goog-api-key"])
        self.paths.append(socket.request.path)
        self.received.append(json.loads(await socket.recv()))
        await socket.send(json.dumps({"setupComplete": {}}).encode())
        self.received.append(json.loads(await socket.recv()))
        for message in self.messages:
            await socket.send(json.dumps(message).encode())
        if self.close is not None:
            await socket.close(self.close)
        else:
            await socket.wait_closed()


@asynccontextmanager
async def client_of(
    google: Google,
    *,
    timeout_s: float = 5.0,
    refuse: Callable[[ServerConnection, Request], Response] | None = None,
) -> AsyncIterator[GeminiLiveClient]:
    async with serve(google, "127.0.0.1", 0, process_request=refuse) as server:
        port = next(iter(server.sockets)).getsockname()[1]
        yield GeminiLiveClient(
            api_key="key-1", model="x-live", timeout_s=timeout_s, url=f"ws://127.0.0.1:{port}"
        )


def reply(**args: Any) -> dict[str, Any]:
    return {"toolCall": {"functionCalls": [{"name": "reply", "args": args}]}}


def said(text: str) -> dict[str, Any]:
    return {"serverContent": {"outputTranscription": {"text": text}}}


DONE = {"serverContent": {"generationComplete": True}}


async def test_the_answer_comes_as_exact_text() -> None:
    google = Google(reply(text="At least 15% [EPR-10(1)]."))
    async with client_of(google) as client:
        assert await client.call(TEXT) == "At least 15% [EPR-10(1)]."
    setup = google.received[0]["setup"]
    assert setup["model"] == "models/x-live"
    assert setup["systemInstruction"]["parts"][0]["text"].startswith("system")
    assert google.received[1]["clientContent"]["turns"][0]["parts"] == [{"text": "question"}]
    assert google.keys == ["key-1"]
    assert "key-1" not in google.paths[0]


async def test_json_follows_the_schema_of_the_prompt() -> None:
    google = Google(reply(topic="rule", note="লক্ষ্য"))
    async with client_of(google) as client:
        assert json.loads(await client.call(JSON)) == {"topic": "rule", "note": "লক্ষ্য"}
    tool = google.received[0]["setup"]["tools"][0]["functionDeclarations"][0]
    assert tool["parametersJsonSchema"] == JSON.schema


async def test_a_spoken_answer_is_read_from_the_transcript() -> None:
    async with client_of(Google(said("Hello "), said("there."), DONE)) as client:
        assert await client.call(TEXT) == "Hello there."


@pytest.mark.parametrize(
    ("google", "prompt"),
    [
        (Google(said('{"topic": "rule"}'), DONE), JSON),  # speech is no safe JSON
        (Google(DONE), TEXT),
        (Google(reply(other="x")), TEXT),
        (Google({"toolCall": {}}), TEXT),
        (Google(close=1011), TEXT),
    ],
)
async def test_a_bad_answer_may_be_tried_again(google: Google, prompt: LlmPrompt) -> None:
    async with client_of(google) as client:
        with pytest.raises(ModelCallError) as error:
            await client.call(prompt)
    assert error.value.retry


@pytest.mark.parametrize("code", [1007, 1008])
async def test_a_refused_request_is_not_repeated(code: int) -> None:
    async with client_of(Google(close=code)) as client:
        with pytest.raises(ModelCallError) as error:
            await client.call(TEXT)
    assert (error.value.reason, error.value.retry) == (f"closed {code}", False)


@pytest.mark.parametrize(("status", "retry"), [(429, True), (403, False)])
async def test_http_errors(status: int, retry: bool) -> None:
    def refuse(socket: ServerConnection, _: Request) -> Response:
        return socket.respond(HTTPStatus(status), "no")

    async with client_of(Google(), refuse=refuse) as client:
        with pytest.raises(ModelCallError) as error:
            await client.call(TEXT)
    assert (error.value.reason, error.value.retry) == (f"HTTP {status}", retry)


async def test_a_silent_server_does_not_hold_the_person() -> None:
    async with client_of(Google(), timeout_s=0.3) as client:
        with pytest.raises(ModelCallError, match="TimeoutError"):
            await client.call(TEXT)


def test_the_name_of_the_model_chooses_the_client() -> None:
    assert isinstance(open_gemini("k", "gemini-3.8-live", 20), GeminiLiveClient)
    assert isinstance(open_gemini("k", "gemini-3.1-flash-lite", 20), GeminiClient)


def test_backup_models_are_a_list_without_repeats() -> None:
    settings = Settings(llm_model="a-live", llm_model_backup="b, c,a-live,")
    assert settings.gemini_models == ["a-live", "b", "c"]
    assert Settings(llm_model="a", llm_model_backup="").gemini_models == ["a"]
