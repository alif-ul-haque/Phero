"""Model clients: ONNX sessions, the LLM client and text embeddings."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

import structlog
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from phero.application.ports.assistant import Llm, LlmCache, TextEmbedder
from phero.application.ports.ml import BrandRecognizer, Detector, ScaleReader
from phero.application.ports.storage import ObjectStorage
from phero.config import Settings
from phero.infrastructure.ai.models.llm import (
    GeminiClient,
    ModelClient,
    OllamaClient,
    ResilientLlm,
)
from phero.infrastructure.ai.models.llm_live import GeminiLiveClient, is_live
from phero.infrastructure.ai.models.not_ready import (
    BrandRecognizerNotReady,
    DetectorNotReady,
    ScaleReaderNotReady,
)

if TYPE_CHECKING:
    from phero.infrastructure.ai.models.ocr import TextReader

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


@lru_cache(maxsize=1)
def _open_text_reader(folder: Path, threads: int) -> TextReader:
    """Packs and scales are read with the same models, so they are loaded only once."""
    from phero.infrastructure.ai.models.ocr import open_reader

    return open_reader(folder, threads=threads)


def open_scale_reader(settings: Settings, storage: ObjectStorage) -> ScaleReader:
    """Reads the scale display. Without its files, the weight is shown as not verified."""
    folder = Path(settings.models_dir) / settings.ocr_model
    if not (folder / "det.onnx").is_file() or not (folder / "rec.onnx").is_file():
        _logger.warning("scale_reader_missing", folder=str(folder))
        return ScaleReaderNotReady()
    from phero.infrastructure.ai.tools.scale import OcrScaleReader

    try:
        reader = _open_text_reader(folder, settings.ort_num_threads)
    except Exception as exc:
        _logger.error("scale_reader_broken", folder=str(folder), error=str(exc))
        return ScaleReaderNotReady()
    return OcrScaleReader(storage, reader, conf_min=float(settings.scale_conf_min))


def open_brand_recognizer(
    settings: Settings,
    storage: ObjectStorage,
    session_factory: async_sessionmaker[AsyncSession],
) -> BrandRecognizer:
    """The brand model first, then reading the pack. Without both, no brand is credited."""
    steps = [
        step
        for step in (
            _open_brand_model(settings, storage, session_factory),
            _open_brand_reader(settings, storage, session_factory),
        )
        if step is not None
    ]
    if not steps:
        return BrandRecognizerNotReady()
    from phero.infrastructure.ai.tools.brands import BrandSteps

    return BrandSteps(steps)


def _open_brand_model(
    settings: Settings,
    storage: ObjectStorage,
    session_factory: async_sessionmaker[AsyncSession],
) -> BrandRecognizer | None:
    file = Path(settings.models_dir) / settings.brand_model / "model.onnx"
    if not file.is_file():
        _logger.warning("brand_model_missing", file=str(file))
        return None
    from phero.infrastructure.ai.models.brand import OnnxBrandClassifier, open_brand_model
    from phero.infrastructure.ai.tools.brand_names import SqlBrandIds

    try:
        model = open_brand_model(file, threads=settings.ort_num_threads)
    except Exception as exc:
        _logger.error("brand_model_broken", file=str(file), error=str(exc))
        return None
    _logger.info("brand_model_ready", version=model.version, classes=list(model.classes))
    return OnnxBrandClassifier(
        storage, model, SqlBrandIds(session_factory), conf_min=float(settings.brand_conf_min)
    )


def _open_brand_reader(
    settings: Settings,
    storage: ObjectStorage,
    session_factory: async_sessionmaker[AsyncSession],
) -> BrandRecognizer | None:
    folder = Path(settings.models_dir) / settings.ocr_model
    if not (folder / "det.onnx").is_file() or not (folder / "rec.onnx").is_file():
        _logger.warning("brand_ocr_missing", folder=str(folder))
        return None
    from phero.infrastructure.ai.tools.brand_names import SqlBrandNames, read_lexicon
    from phero.infrastructure.ai.tools.brands import OcrBrandRecognizer, OcrLimits

    try:
        reader = _open_text_reader(folder, settings.ort_num_threads)
        lexicon = read_lexicon(Path(settings.brand_lexicon_file))
    except Exception as exc:
        _logger.error("brand_ocr_broken", folder=str(folder), error=str(exc))
        return None
    _logger.info("brand_ocr_ready", version=reader.version, lexicon_brands=len(lexicon))
    return OcrBrandRecognizer(
        storage,
        reader,
        SqlBrandNames(session_factory, lexicon),
        limits=OcrLimits(
            match_min=float(settings.ocr_match_min),
            conf_min=float(settings.ocr_conf_min),
            budget_s=settings.ocr_budget_s,
        ),
    )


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
            # Google counts every model on its own, so the next one helps when one is busy.
            clients.extend(
                open_gemini(settings.gemini_api_key, model, settings.llm_timeout_s)
                for model in settings.gemini_models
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
        clients,
        cache=cache,
        cache_models=[*settings.gemini_models, settings.ollama_model],
    )


def open_gemini(api_key: str, model: str, timeout_s: float) -> ModelClient:
    """The right client for this Gemini model: Live models speak another protocol."""
    client = GeminiLiveClient if is_live(model) else GeminiClient
    return client(api_key=api_key, model=model, timeout_s=timeout_s)
