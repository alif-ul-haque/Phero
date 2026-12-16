"""Boxes as left, top, right, bottom, each from 0 to 1 of the photo's width or height."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

MIN_SIDE = 0.002  # About 1 pixel at 640: smaller boxes are slips of the mouse.


@dataclass(frozen=True)
class Box:
    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def usable(self) -> bool:
        return self.x1 - self.x0 >= MIN_SIDE and self.y1 - self.y0 >= MIN_SIDE

    def to_yolo(self) -> tuple[float, float, float, float]:
        """Centre x, centre y, width, height."""
        return (
            (self.x0 + self.x1) / 2,
            (self.y0 + self.y1) / 2,
            self.x1 - self.x0,
            self.y1 - self.y0,
        )


def _clip(value: float) -> float:
    return min(1.0, max(0.0, value))


def from_points(points: Iterable[tuple[float, float]]) -> Box:
    """The upright box around a turned box or a polygon, cut off at the edge of the photo."""
    xs, ys = zip(*points, strict=True)
    return Box(_clip(min(xs)), _clip(min(ys)), _clip(max(xs)), _clip(max(ys)))


def from_coco(bbox: Sequence[float], width: float, height: float) -> Box:
    """COCO: left, top, width, height in pixels."""
    x, y, w, h = bbox
    return from_points([(x / width, y / height), ((x + w) / width, (y + h) / height)])


def from_yolo(values: Sequence[float]) -> Box:
    """YOLO: 4 numbers are a box (centre and size); more are the corners of a shape."""
    if len(values) == 4:
        cx, cy, w, h = values
        return from_points([(cx - w / 2, cy - h / 2), (cx + w / 2, cy + h / 2)])
    if len(values) < 6 or len(values) % 2:
        raise ValueError(f"not a box or a polygon: {len(values)} numbers")
    return from_points(zip(values[::2], values[1::2], strict=True))
