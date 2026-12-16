"""Read the photos and labels of a downloaded dataset, in COCO or YOLO format."""

import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import yaml

from phero_ml.boxes import Box, from_coco, from_yolo

PHOTO_TYPES = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


@dataclass(frozen=True)
class Item:
    label: str
    box: Box


@dataclass(frozen=True)
class RawPhoto:
    dataset: str
    path: Path
    items: tuple[Item, ...]

    @property
    def original(self) -> str:
        """The name before the upload. Roboflow adds `.rf.<hash>`, a new one for every copy."""
        return self.path.name.split(".rf.")[0] if ".rf." in self.path.name else self.path.stem


def read_coco(dataset: str, annotations: Path) -> list[RawPhoto]:
    """One `_annotations.coco.json` with its photos in the same folder."""
    data = json.loads(annotations.read_text(encoding="utf-8"))
    names = {row["id"]: row["name"] for row in data["categories"]}
    boxes = defaultdict(list)
    for row in data["annotations"]:
        boxes[row["image_id"]].append(row)
    photos = []
    for image in data["images"]:
        items = tuple(
            Item(names[r["category_id"]], from_coco(r["bbox"], image["width"], image["height"]))
            for r in boxes[image["id"]]
        )
        photos.append(RawPhoto(dataset, annotations.parent / image["file_name"], items))
    return photos


def read_yolo(dataset: str, data_yaml: Path) -> list[RawPhoto]:
    """A folder with `data.yaml` and `<split>/images` next to `<split>/labels`."""
    names = yaml.safe_load(data_yaml.read_text(encoding="utf-8"))["names"]
    by_id = (
        dict(enumerate(names)) if isinstance(names, list) else {int(k): v for k, v in names.items()}
    )
    photos = []
    for path in sorted(data_yaml.parent.rglob("*")):
        if path.suffix.lower() not in PHOTO_TYPES or "images" not in path.parts:
            continue
        at = len(path.parts) - 1 - path.parts[::-1].index("images")
        labels = Path(*path.parts[:at], "labels", *path.parts[at + 1 :]).with_suffix(".txt")
        if not labels.exists():
            raise FileNotFoundError(f"no labels for {path}")
        items = []
        for line in labels.read_text(encoding="utf-8").splitlines():
            if line.strip():
                index, *numbers = line.split()
                items.append(Item(by_id[int(index)], from_yolo([float(n) for n in numbers])))
        photos.append(RawPhoto(dataset, path, tuple(items)))
    return photos


def read_dataset(dataset: str, folder: Path) -> list[RawPhoto]:
    """Find out the format and read every split of the dataset."""
    coco = sorted(folder.rglob("*.coco.json"))
    if coco:
        return [photo for file in coco for photo in read_coco(dataset, file)]
    configs = sorted(folder.rglob("data.yaml"))
    if len(configs) != 1:
        raise FileNotFoundError(f"{folder}: no COCO file and {len(configs)} data.yaml files")
    return read_yolo(dataset, configs[0])
