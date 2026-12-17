"""Reads printed text in a photo: PaddleOCR models in ONNX form, on the CPU (ML-05, FR-BRD-02).

The first model marks where text is, the second one reads it. Packs lie on the mat in any
direction, so every line is read the right way up and upside down, and the surer reading counts.
The models know Latin letters, but no Bangla.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import onnxruntime as ort
from numpy.typing import NDArray

type Array = NDArray[Any]

# How PaddleOCR prepares photos and turns its text map into boxes (its own default values).
_TEXT_MIN = 0.3
_BOX_MIN = 0.5
_BOX_GROWTH = 1.6
_STEP_PX = 32
_LINE_HEIGHT_PX = 48

_SIDE_PX = 736
_MAX_LINES = 12
_MAX_LINE_RATIO = 20


@dataclass(frozen=True, slots=True)
class TextLine:
    text: str
    conf: float
    height: float = 0.0  # Pixels in the resized photo, to compare lines of one photo.


@dataclass(frozen=True, slots=True)
class TextReader:
    """Both models. `find` gives the text map of a photo, `read` the letters of one line."""

    version: str
    letters: tuple[str, ...]
    find: Callable[[Array], Array]
    read: Callable[[Array], Array]

    def lines(self, photo: Array, *, upright: bool = False) -> tuple[TextLine, ...]:
        """The largest text lines of a photo. Brand names are printed large.

        With `upright`, the photo has a right way up: steep lines are skipped, and no line is read
        upside down. Block digits need this, because 2, 5 and 8 stay digits when they are turned.
        """
        scale = _SIDE_PX / max(photo.shape[:2])
        way = cv2.INTER_CUBIC if scale > 1 else cv2.INTER_AREA
        photo = cv2.resize(photo, None, fx=scale, fy=scale, interpolation=way)
        height, width = (max(round(side / _STEP_PX), 1) * _STEP_PX for side in photo.shape[:2])
        photo = cv2.resize(photo, (width, height))
        boxes = find_boxes(self.find(_scaled(photo)[None])[0, 0])
        if upright:
            boxes = [box for box in boxes if not is_steep(box)]
        found = (
            replace(self._read(straighten(photo, box), upright), height=line_height(box))
            for box in boxes[:_MAX_LINES]
        )
        return tuple(line for line in found if line.text)

    def _read(self, line: Array, upright: bool) -> TextLine:
        ways = [line] if upright else [line, np.rot90(line, 2)]
        rows = self.read(np.stack([_scaled(way) for way in ways]))
        return max((decode(row, self.letters) for row in rows), key=lambda r: r.conf)


def open_reader(folder: Path, *, threads: int) -> TextReader:
    """Load `det.onnx` and `rec.onnx`. The letters are stored inside the second file."""
    options = ort.SessionOptions()
    options.intra_op_num_threads = threads
    # Every line has another width. Keeping memory for each of them would only cost RAM.
    options.enable_cpu_mem_arena = False
    digest = hashlib.sha256()
    sessions = []
    for name in ("det.onnx", "rec.onnx"):
        data = (folder / name).read_bytes()
        digest.update(data)
        sessions.append(
            ort.InferenceSession(data, options, providers=["CPUExecutionProvider"]),
        )
    stored = sessions[1].get_modelmeta().custom_metadata_map.get("character", "")
    if not stored:
        raise ValueError("The text model has no list of letters")
    # Number 0 means "no letter", and the space comes last.
    letters = ("", *stored.splitlines(), " ")

    def runner(session: ort.InferenceSession) -> Callable[[Array], Array]:
        name = session.get_inputs()[0].name
        return lambda batch: np.asarray(session.run(None, {name: batch})[0])

    reader = TextReader(
        version=f"ocr-{digest.hexdigest()[:12]}",
        letters=letters,
        find=runner(sessions[0]),
        read=runner(sessions[1]),
    )
    known = reader.read(np.zeros((1, 3, _LINE_HEIGHT_PX, 320), np.float32)).shape[-1]
    if known != len(letters):
        raise ValueError(f"The text model has {known} letters, but its list has {len(letters)}")
    return reader


def _scaled(photo: Array) -> Array:
    return photo.transpose(2, 0, 1).astype(np.float32) / 127.5 - 1.0


def find_boxes(text_map: Array) -> list[Array]:
    """Turned rectangles around the text, the highest letters first."""
    mask = cv2.dilate((text_map > _TEXT_MIN).astype(np.uint8), np.ones((2, 2), np.uint8))
    outlines, _ = cv2.findContours(mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    found: list[tuple[float, Array]] = []
    for outline in outlines:
        centre, (width, height), angle = cv2.minAreaRect(outline)
        if min(width, height) < 3:
            continue
        inside = np.zeros(mask.shape, np.uint8)
        cv2.fillPoly(inside, [cv2.boxPoints((centre, (width, height), angle)).astype(np.int32)], 1)
        if cv2.mean(text_map, inside)[0] < _BOX_MIN:
            continue
        # The model marks only the middle of a line, so the box has to grow.
        edge = width * height * _BOX_GROWTH / (width + height)
        size = (width + edge, height + edge)
        found.append((min(size), cv2.boxPoints((centre, size, angle))))
    return [box for _, box in sorted(found, key=lambda pair: -pair[0])]


def line_height(box: Array) -> float:
    return float(min(np.linalg.norm(box[1] - box[0]), np.linalg.norm(box[2] - box[1])))


def is_steep(box: Array) -> bool:
    """The line runs more up and down than from left to right."""
    along = max(box[1] - box[0], box[2] - box[1], key=lambda side: float(np.linalg.norm(side)))
    return bool(abs(along[1]) > abs(along[0]))


def straighten(photo: Array, box: Array) -> Array:
    """Cut one line out of the photo and lay it flat, at the height that the model reads."""
    if np.linalg.norm(box[1] - box[0]) < np.linalg.norm(box[2] - box[1]):
        box = np.roll(box, -1, axis=0)
    if box[1][0] < box[0][0]:
        box = np.roll(box, -2, axis=0)  # From left to right, as the line lies in the photo.
    along, up = box[1] - box[0], box[2] - box[1]
    ratio = float(np.linalg.norm(along) / max(float(np.linalg.norm(up)), 1.0))
    width = round(_LINE_HEIGHT_PX * min(max(ratio, 1.0), _MAX_LINE_RATIO))
    right, bottom = width - 1, _LINE_HEIGHT_PX - 1
    target = np.array([[0, 0], [right, 0], [right, bottom], [0, bottom]], np.float32)
    return cv2.warpPerspective(
        photo,
        cv2.getPerspectiveTransform(box, target),
        (width, _LINE_HEIGHT_PX),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE,
    )


def decode(scores: Array, letters: tuple[str, ...]) -> TextLine:
    """One column per small step along the line. Repeats and empty steps are dropped."""
    best = scores.argmax(axis=1)
    keep = (best != 0) & (best != np.concatenate([[0], best[:-1]]))
    if not keep.any():
        return TextLine("", 0.0)
    text = "".join(letters[number] for number in best[keep])
    return TextLine(text.strip(), float(scores.max(axis=1)[keep].mean()))
