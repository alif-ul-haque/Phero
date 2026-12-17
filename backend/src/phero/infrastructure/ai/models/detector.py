"""The plastic detector: a YOLO26 model in ONNX form, on the CPU (ML-03, FR-VER-02).

The photo is shrunk into a square without changing its shape, and the rest is filled with grey.
That is how the photos looked in training. The boxes are then moved back to the original photo.

YOLO26 gives every item once, so overlapping boxes do not have to be cleaned up.
"""

from __future__ import annotations

import ast
import asyncio
import hashlib
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import onnxruntime as ort
from numpy.typing import NDArray

from phero.application.ports.ml import Box, Detection, DetectionResult, ImageRef
from phero.application.ports.storage import ObjectStorage
from phero.domain.model.verification import DetectorClass
from phero.infrastructure.ai.tools.mat import Photo, decode_photo

type Array = NDArray[Any]

_GREY = (114, 114, 114)
_VALUES_PER_ITEM = 6  # x1, y1, x2, y2, confidence, class


@dataclass(frozen=True, slots=True)
class DetectorModel:
    """A loaded model. `run` takes one prepared photo and gives one row per item."""

    version: str
    side_px: int
    classes: tuple[DetectorClass, ...]
    run: Callable[[Array], Array]


def open_model(file: Path, *, threads: int) -> DetectorModel:
    """Load the file and check that it is a detector for our six classes."""
    options = ort.SessionOptions()
    options.intra_op_num_threads = threads
    session = ort.InferenceSession(str(file), options, providers=["CPUExecutionProvider"])
    image, (output,) = session.get_inputs()[0], session.get_outputs()
    _, channels, height, width = image.shape
    if channels != 3 or height != width or not isinstance(height, int):
        raise ValueError(f"The detector takes {image.shape}, expected a square colour photo")
    if output.shape[-1] != _VALUES_PER_ITEM:
        raise ValueError(f"The detector gives {output.shape}, expected one row per item")

    def run(photo: Array) -> Array:
        rows: Array = np.asarray(session.run([output.name], {image.name: photo})[0])[0]
        return rows

    model = DetectorModel(
        version=f"detector-{hashlib.sha256(file.read_bytes()).hexdigest()[:12]}",
        side_px=height,
        classes=read_classes(session.get_modelmeta().custom_metadata_map.get("names", "")),
        run=run,
    )
    # The first run is slow. Do it now, not while a shopkeeper waits.
    model.run(np.zeros((1, 3, height, height), dtype=np.float32))
    return model


def read_classes(names: str) -> tuple[DetectorClass, ...]:
    """The class names stored in the model file, in order. Other names mean another model."""
    try:
        by_number: dict[int, str] = ast.literal_eval(names)
        classes = tuple(DetectorClass(by_number[number]) for number in range(len(by_number)))
    except (ValueError, SyntaxError, KeyError, TypeError) as exc:
        raise ValueError(f"The detector has unknown classes: {names[:200]}") from exc
    if set(classes) != set(DetectorClass):
        raise ValueError(f"The detector does not have all classes: {names[:200]}")
    return classes


class OnnxDetector:
    """Finds the items in a stored photo. Items below `conf_min` are left out."""

    def __init__(self, storage: ObjectStorage, model: DetectorModel, *, conf_min: float) -> None:
        self._storage = storage
        self._model = model
        self._conf_min = conf_min

    async def detect(self, image: ImageRef) -> DetectionResult:
        data = await self._storage.get(image.storage_key)
        items = await asyncio.to_thread(self._detect, data)
        return DetectionResult(items=items, model_version=self._model.version)

    def _detect(self, data: bytes) -> tuple[Detection, ...]:
        photo = decode_photo(data)
        prepared, scale, left, top = prepare(photo, self._model.side_px)
        rows = self._model.run(prepared)
        rows = rows[rows[:, 4] >= self._conf_min]
        rows = rows[np.argsort(-rows[:, 4], kind="stable")]
        height, width = photo.shape[:2]
        return read_rows(
            rows,
            classes=self._model.classes,
            offset=(left, top),
            size=(width * scale, height * scale),
        )


def prepare(photo: Photo, side_px: int) -> tuple[Array, float, int, int]:
    """The photo as the model wants it, its scale, and the grey border left of and above it."""
    height, width = photo.shape[:2]
    scale = min(side_px / width, side_px / height)
    new_width, new_height = round(width * scale), round(height * scale)
    if (new_width, new_height) != (width, height):
        photo = cv2.resize(photo, (new_width, new_height), interpolation=cv2.INTER_LINEAR)
    # Half a pixel too much goes to the right and the bottom, like in training.
    left = round((side_px - new_width) / 2 - 0.1)
    top = round((side_px - new_height) / 2 - 0.1)
    photo = cv2.copyMakeBorder(
        photo,
        top,
        side_px - new_height - top,
        left,
        side_px - new_width - left,
        cv2.BORDER_CONSTANT,
        value=_GREY,
    )
    rgb = photo[:, :, ::-1].transpose(2, 0, 1)
    return np.ascontiguousarray(rgb, dtype=np.float32)[None] / 255.0, scale, left, top


def read_rows(
    rows: Array,
    *,
    classes: Sequence[DetectorClass],
    offset: tuple[int, int],
    size: tuple[float, float],
) -> tuple[Detection, ...]:
    """Turn model rows into items. Boxes are cut at the edge of the photo."""
    items = []
    for x1, y1, x2, y2, conf, number in rows.tolist():
        left, right = (_share(x - offset[0], size[0]) for x in (x1, x2))
        top, bottom = (_share(y - offset[1], size[1]) for y in (y1, y2))
        if left >= right or top >= bottom:
            continue  # It lies in the grey border.
        items.append(
            Detection(
                cls=classes[int(number)],
                conf=round(conf, 4),
                box=Box(left, top, right, bottom),
            )
        )
    return tuple(items)


def _share(position: float, length: float) -> float:
    return round(min(max(position / length, 0.0), 1.0), 5)
