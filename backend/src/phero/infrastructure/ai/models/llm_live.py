"""Gemini Live models (such as `gemini-3.8-live`) as a normal text model.

A Live model talks over a WebSocket and answers with sound only. Its spoken words are no safe text:
"[EPR-10(1)]" or JSON may come back changed. So the model gets one function, `reply`, and sends the
answer as the argument of that function, which is exact text. If it speaks anyway, the written
transcript of a plain answer is used, and the guards check it like every other draft.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed, InvalidStatus, WebSocketException

from phero.application.ports.assistant import LlmPrompt
from phero.infrastructure.ai.models.llm import RETRY_STATUS, ModelCallError

LIVE_URL = (
    "wss://generativelanguage.googleapis.com/ws/"
    "google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
)
_USE_REPLY = "\n\nSend your reply by calling the function `reply` once. Do not speak."
_TEXT_SCHEMA = {
    "type": "object",
    "properties": {"text": {"type": "string"}},
    "required": ["text"],
}
# Close codes of a server that is restarting, broken or overloaded for a moment.
_RETRY_CLOSE = frozenset({1001, 1006, 1011, 1012, 1013})
# At debug level the package would log the headers, and the API key is one of them.
_quiet = logging.getLogger("phero.llm_live")
_quiet.setLevel(logging.WARNING)


def is_live(model: str) -> bool:
    """Whether this Gemini model works only over the Live API."""
    return "-live" in model


class GeminiLiveClient:
    """One question, one connection, one answer."""

    def __init__(
        self, *, api_key: str, model: str, timeout_s: float = 20.0, url: str = LIVE_URL
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._timeout_s = timeout_s
        self._url = url

    @property
    def model(self) -> str:
        return self._model

    async def call(self, prompt: LlmPrompt) -> str:
        try:
            async with asyncio.timeout(self._timeout_s):
                return await self._talk(prompt)
        except InvalidStatus as exc:
            status = exc.response.status_code
            raise ModelCallError(f"HTTP {status}", retry=status in RETRY_STATUS) from None
        except ConnectionClosed as exc:
            code = exc.rcvd.code if exc.rcvd is not None else 1006
            raise ModelCallError(f"closed {code}", retry=code in _RETRY_CLOSE) from None
        except (OSError, WebSocketException) as exc:  # a timeout is an OSError too
            raise ModelCallError(type(exc).__name__, retry=True) from None
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            raise ModelCallError("unreadable answer", retry=True) from None

    async def _talk(self, prompt: LlmPrompt) -> str:
        async with connect(
            self._url,
            additional_headers={"x-goog-api-key": self._api_key},
            open_timeout=None,  # the timeout of the whole call counts
            close_timeout=1,
            max_size=None,
            logger=_quiet,
        ) as socket:
            await socket.send(json.dumps({"setup": self._setup(prompt)}))
            await socket.recv()
            turn = {"role": "user", "parts": [{"text": prompt.user}]}
            await socket.send(
                json.dumps({"clientContent": {"turns": [turn], "turnComplete": True}})
            )
            spoken = ""
            while True:
                message = json.loads(await socket.recv())
                if "toolCall" in message:
                    args = message["toolCall"]["functionCalls"][0]["args"]
                    if prompt.schema is not None:
                        return json.dumps(args, ensure_ascii=False)
                    return str(args["text"])
                content = message.get("serverContent", {})
                spoken += str(content.get("outputTranscription", {}).get("text", ""))
                # `turnComplete` comes only after the sound would have been played: do not wait.
                if content.get("generationComplete") or content.get("turnComplete"):
                    if prompt.schema is None and spoken.strip():
                        return spoken
                    raise ModelCallError("spoke instead of writing", retry=True)

    def _setup(self, prompt: LlmPrompt) -> dict[str, Any]:
        reply = {
            "name": "reply",
            "description": "Sends the complete reply. Use it for every reply; never speak.",
            "parametersJsonSchema": prompt.schema or _TEXT_SCHEMA,
        }
        return {
            "model": f"models/{self._model}",
            "generationConfig": {"responseModalities": ["AUDIO"], "temperature": 0},
            "outputAudioTranscription": {},
            "systemInstruction": {"parts": [{"text": prompt.system + _USE_REPLY}]},
            "tools": [{"functionDeclarations": [reply]}],
        }
