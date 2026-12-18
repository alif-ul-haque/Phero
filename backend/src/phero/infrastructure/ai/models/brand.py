"""The brand model: an EfficientNet in ONNX form, on the CPU (ML-04, FR-BRD-01).

It looks at the whole pack, so it also knows packs whose name is in Bangla, torn or dirty. It was
trained on sachets only, and may answer "other": none of the brands that it knows.

The file holds the brand keys and the temperature that makes its confidence honest.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol
from uuid import UUID

import cv2
import numpy as np
import onnxruntime as ort
from numpy.typing import NDArray

from phero.application.ports.ml import Box, BrandPrediction, BrandResult, Detection, ImageRef
from phero.application.ports.storage import ObjectStorage
from phero.domain.model.verification import BrandSource, DetectorClass

type Array = NDArray[Any]

UNKNOWN = BrandPrediction(brand_id=None, conf=0.0, source=BrandSource.UNKNOWN)
OTHER = "other"

# All of this must be the same as in training (ml/src/phero_ml/brands.py and train_brand.py).
_MARGIN = 0.04
_GREY = 114
_MEAN = np.array([0.485, 0.456, 0.406], np.float32)
_STD = np.array([0.229, 0.224, 0.225], np.float32)

_MIN_SIDE_PX = 24
_BATCH = 16


@dataclass(frozen=True, slots=True)
class BrandModel:
    """A loaded model. `run` takes prepared packs and gives one row per pack."""

    version: str
    side_px: int
    classes: tuple[str, ...]  # Brand keys, and "other".
    temperature: float
    run: Callable[[Array], Array]


class BrandIds(Protocol):
    """The brands that take part, by key."""

    async def load(self) -> Mapping[str, UUID]: ...


def open_brand_model(file: Path, *, threads: int) -> BrandModel:
    """Load the file and check that it names brands."""
    options = ort.SessionOptions()
    options.intra_op_num_threads = threads
    session = ort.InferenceSession(str(file), options, providers=["CPUExecutionProvider"])
    image, (output,) = session.get_inputs()[0], session.get_outputs()
    _, channels, height, width = image.shape
    if channels != 3 or height != width or not isinstance(height, int):
        raise ValueError(f"The brand model takes {image.shape}, expected square colour photos")
    notes = session.get_modelmeta().custom_metadata_map
    classes, temperature = read_notes(notes)
    if output.shape[-1] != len(classes):
        raise ValueError(f"The brand model gives {output.shape}, but names {len(classes)} classes")

    def run(packs: Array) -> Array:
        rows: Array = np.asarray(session.run([output.name], {image.name: packs})[0])
        return rows

    model = BrandModel(
        version=f"brand-{hashlib.sha256(file.read_bytes()).hexdigest()[:12]}",
        side_px=height,
        classes=classes,
        temperature=temperature,
        run=run,
    )
    # The first run is slow. Do it now, not while a shopkeeper waits.
    model.run(np.zeros((1, 3, height, height), dtype=np.float32))
    return model


def read_notes(notes: Mapping[str, str]) -> tuple[tuple[str, ...], float]:
    """The brand keys and the temperature that are stored in the model file."""
    try:
        classes = tuple(str(key) for key in json.loads(notes["classes"]))
        temperature = float(notes["temperature"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("The brand model does not say which brands it knows") from exc
    if OTHER not in classes or len(set(classes)) != len(classes) or not 0 < temperature < 100:
        raise ValueError(f"The brand model has wrong notes: {classes}, {temperature}")
    return classes, temperature


class OnnxBrandClassifier:
    """Names the brand of each sachet, or leaves it unknown below `conf_min` (AI-10)."""

    def __init__(
        self, storage: ObjectStorage, model: BrandModel, brands: BrandIds, *, conf_min: float
    ) -> None:
        self._storage = storage
        self._model = model
        self._brands = brands
        self._conf_min = conf_min

    async def recognize(self, image: ImageRef, items: Sequence[Detection]) -> BrandResult:
        predictions = [UNKNOWN] * len(items)
        ids = await self._brands.load()
        # It has never seen a bottle or a cup, so its answer there would be a guess.
        sachets = [i for i, item in enumerate(items) if item.cls is DetectorClass.SACHET_PACKET]
        if sachets and any(key in ids for key in self._model.classes):
            data = await self._storage.get(image.storage_key)
            boxes = [items[i].box for i in sachets]
            answers = await asyncio.to_thread(self._name_all, data, boxes)
            for index, (key, sure) in zip(sachets, answers, strict=True):
                if key in ids and sure >= self._conf_min:
                    predictions[index] = BrandPrediction(
                        ids[key], round(sure, 4), BrandSource.CLASSIFIER
                    )
        return BrandResult(tuple(predictions), self._model.version)

    def _name_all(self, data: bytes, boxes: Sequence[Box]) -> list[tuple[str, float]]:
        """The most likely class of every pack and how sure that is."""
        photo = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        if photo is None:
            raise ValueError("The photo could not be decoded")
        answers = [(OTHER, 0.0)] * len(boxes)
        packs = [(i, cut_out(photo, box)) for i, box in enumerate(boxes)]
        packs = [(i, pack) for i, pack in packs if min(pack.shape[:2]) >= _MIN_SIDE_PX]
        for start in range(0, len(packs), _BATCH):
            part = packs[start : start + _BATCH]
            rows = self._model.run(np.stack([prepare(p, self._model.side_px) for _, p in part]))
            chances = softmax(rows / self._model.temperature)
            for (index, _), row in zip(part, chances, strict=True):
                best = int(row.argmax())
                answers[index] = (self._model.classes[best], float(row[best]))
        return answers


def cut_out(photo: Array, box: Box) -> Array:
    """The pack with a small border, because boxes are not exact."""
    height, width = photo.shape[:2]
    x, y = (box.x2 - box.x1) * _MARGIN, (box.y2 - box.y1) * _MARGIN
    return photo[
        max(0, int((box.y1 - y) * height)) : min(height, int((box.y2 + y) * height)),
        max(0, int((box.x1 - x) * width)) : min(width, int((box.x2 + x) * width)),
    ]


def prepare(pack: Array, side_px: int) -> Array:
    """The whole pack in a grey square, as the model saw it in training."""
    height, width = pack.shape[:2]
    scale = side_px / max(height, width)
    new_width, new_height = max(1, round(width * scale)), max(1, round(height * scale))
    how = cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR
    small = cv2.resize(pack, (new_width, new_height), interpolation=how)
    canvas = np.full((side_px, side_px, 3), _GREY, np.uint8)
    top, left = (side_px - new_height) // 2, (side_px - new_width) // 2
    canvas[top : top + new_height, left : left + new_width] = small
    rgb = canvas[:, :, ::-1].astype(np.float32) / 255
    return np.ascontiguousarray(((rgb - _MEAN) / _STD).transpose(2, 0, 1))


def softmax(rows: Array) -> Array:
    powers = np.exp(rows - rows.max(axis=1, keepdims=True))
    chances: Array = powers / powers.sum(axis=1, keepdims=True)
    return chances
