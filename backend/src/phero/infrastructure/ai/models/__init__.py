"""Model clients: ONNX sessions, the LLM client and text embeddings."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from pathlib import Path

import structlog

from phero.application.ports.assistant import Llm, LlmCache, TextEmbedder
from phero.application.ports.ml import Detector
from phero.application.ports.storage import ObjectStorage
from phero.config import Settings
from phero.infrastructure.ai.models.llm import (
    GeminiClient,
    ModelClient,
    OllamaClient,
    ResilientLlm,
)
from phero.infrastructure.ai.models.not_ready import DetectorNotReady

_logger = structlog.get_logger(__name__)


def open_detector(settings: Settings, storage: ObjectStorage) -> Detector:
    """The plastic detector. Without a good model file, every drop-off is held for a person."""
    file = Path(settings.models_dir) / settings.detector_model / "model.onnx"
    if not file.is_file():
        _logger.warning("detector_missing", file=str(file))
        return DetectorNotReady()
    from phero.infrastructure.ai.models.detector import OnnxDetector, open_model

    try:
        model = open_model(file, threads=settings.ort_num_threads)
    except Exception as exc:
        _logger.error("detector_broken", file=str(file), error=str(exc))
        return DetectorNotReady()
    _logger.info("detector_ready", version=model.version, side_px=model.side_px)
    return OnnxDetector(storage, model, conf_min=float(settings.det_conf_min))


def open_embedder(settings: Settings) -> TextEmbedder | None:
    """The embedding model, or None when its files are missing or broken."""
    folder = Path(settings.models_dir) / settings.embedding_model
    if not (folder / "model.onnx").is_file() or not (folder / "tokenizer.json").is_file():
        _logger.warning("embedding_model_missing", folder=str(folder))
        return None
    # Imported here, so the API starts quickly and works without the model libraries.
    from phero.infrastructure.ai.models.embedder import E5Embedder

    try:
        return E5Embedder(folder, threads=settings.ort_num_threads)
    except Exception as exc:
        _logger.error("embedding_model_broken", folder=str(folder), error=type(exc).__name__)
        return None


class LazyEmbedder:
    """Opens the embedding model at the first question, so it costs no memory before that."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._embedder: TextEmbedder | None = None
        self._opened = False
        self._lock = asyncio.Lock()

    async def embed_query(self, text: str) -> list[float]:
        return await (await self._open()).embed_query(text)

    async def embed_passages(self, texts: Sequence[str]) -> list[list[float]]:
        return await (await self._open()).embed_passages(texts)

    async def _open(self) -> TextEmbedder:
        async with self._lock:
            if not self._opened:
                self._embedder = await asyncio.to_thread(open_embedder, self._settings)
                self._opened = True
        if self._embedder is None:
            raise RuntimeError("The embedding model is not installed")
        return self._embedder


def open_llm(settings: Settings, cache: LlmCache) -> Llm:
    """The language models in the order of `LLM_PROVIDER`; `cache` uses stored answers only."""
    clients: list[ModelClient] = []
    if settings.llm_provider == "gemini":
        if settings.gemini_api_key:
            clients.append(
                GeminiClient(
                    api_key=settings.gemini_api_key,
                    model=settings.llm_model,
                    timeout_s=settings.llm_timeout_s,
                )
            )
        else:
            _logger.warning("gemini_api_key_missing")
    if settings.llm_provider in ("gemini", "ollama"):
        clients.append(
            OllamaClient(
                base_url=settings.ollama_url,
                model=settings.ollama_model,
                timeout_s=settings.llm_timeout_s,
            )
        )
    return ResilientLlm(
        clients, cache=cache, cache_models=[settings.llm_model, settings.ollama_model]
    )
