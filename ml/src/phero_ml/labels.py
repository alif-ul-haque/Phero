"""The six detector classes, and what the labels of other datasets become."""

from dataclasses import dataclass
from pathlib import Path

import yaml

from phero_ml.paths import CONFIGS

REJECT = "reject"
SKIP_PHOTO = "skip_photo"


class UnknownLabelError(Exception):
    """A dataset uses a label that the label map does not list."""


@dataclass(frozen=True)
class LabelMap:
    classes: tuple[str, ...]  # The position is the class index.
    sources: dict[str, dict[str, str]]

    def target(self, dataset: str, label: str) -> str:
        """A class name, REJECT or SKIP_PHOTO."""
        try:
            return self.sources[dataset][label]
        except KeyError:
            raise UnknownLabelError(f"{dataset}: label {label!r} is not in labelmap.yaml") from None


def load_label_map(path: Path = CONFIGS / "labelmap.yaml") -> LabelMap:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    rows = sorted(data["classes"], key=lambda row: row["id"])
    if [row["id"] for row in rows] != list(range(len(rows))):
        raise ValueError("class ids must be 0, 1, 2, ... without gaps")
    classes = tuple(row["name"] for row in rows)
    allowed = {*classes, REJECT, SKIP_PHOTO}
    for dataset, labels in data["sources"].items():
        if wrong := set(labels.values()) - allowed:
            raise ValueError(f"{dataset}: unknown class {sorted(wrong)}")
    return LabelMap(classes=classes, sources=data["sources"])
