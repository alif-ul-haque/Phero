"""Text embeddings with multilingual-e5-small as an ONNX model, on the CPU (AG-05)."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

EMBEDDING_SIZE = 384
_MAX_TOKENS = 512


class E5Embedder:
    """English and Bangla texts with the same meaning get almost the same vector.

    The model was trained with the words `query:` and `passage:` in front of every text.
    """

    def __init__(self, folder: Path, *, threads: int) -> None:
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        self._session = ort.InferenceSession(
            str(folder / "model.onnx"), options, providers=["CPUExecutionProvider"]
        )
        self._inputs = {item.name for item in self._session.get_inputs()}
        self._tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self._tokenizer.enable_truncation(_MAX_TOKENS)
        self._tokenizer.enable_padding(pad_id=1, pad_token="<pad>")

    async def embed_query(self, text: str) -> list[float]:
        return (await asyncio.to_thread(self._embed, [f"query: {text}"]))[0]

    async def embed_passages(self, texts: Sequence[str]) -> list[list[float]]:
        # One at a time: the small model rounds differently when texts share a batch.
        prefixed = [f"passage: {text}" for text in texts]
        return await asyncio.to_thread(lambda: [self._embed([text])[0] for text in prefixed])

    def _embed(self, texts: list[str]) -> list[list[float]]:
        encoded = self._tokenizer.encode_batch(texts)
        ids = np.array([item.ids for item in encoded], dtype=np.int64)
        mask = np.array([item.attention_mask for item in encoded], dtype=np.int64)
        feed = {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
        hidden = np.asarray(
            self._session.run(None, {k: v for k, v in feed.items() if k in self._inputs})[0]
        )
        weights = mask[..., None]
        mean = (hidden * weights).sum(axis=1) / weights.sum(axis=1)
        unit = mean / np.linalg.norm(mean, axis=1, keepdims=True)
        return [[float(value) for value in row] for row in unit]
