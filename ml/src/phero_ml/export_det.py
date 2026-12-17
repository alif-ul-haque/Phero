"""Turn the trained detector into the ONNX file that the app loads (ML-03).

    python -m phero_ml.export_det ml/runs/merged/weights/best.pt

Writes `ml/models/detector/model.onnx` and compares it with the original on test photos. The
file is only kept when both find the same items.

YOLO26 has two outputs. The app uses the one that gives every item once (`nms=False`). Training
scores come from the other one, which needs a clean-up step. `--score` therefore tests the ONNX file
itself on all test photos. That takes some minutes.
"""

import argparse
import hashlib
import json
import random
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import yaml

from phero_ml.fetch_models import MODELS
from phero_ml.paths import PROCESSED, REPO, REPORTS
from phero_ml.train_det import evaluate

# Items below this confidence are noise and may differ.
CONF = 0.05
# Largest difference that cannot change a result: 1% confidence, half a pixel.
MAX_CONF_DIFF = 0.01
MAX_BOX_DIFF_PX = 0.5
# A few weak items near CONF may be found by only one of the two.
MAX_UNMATCHED = 0.01


def square(photo: np.ndarray, side: int) -> np.ndarray:
    """The photo in a grey square, as the model wants it. The app does the same."""
    scale = side / max(photo.shape[:2])
    photo = cv2.resize(photo, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)
    height, width = min(photo.shape[0], side), min(photo.shape[1], side)
    canvas = np.full((side, side, 3), 114, np.uint8)
    top, left = (side - height) // 2, (side - width) // 2
    canvas[top : top + height, left : left + width] = photo[:height, :width]
    return canvas[:, :, ::-1].transpose(2, 0, 1)[None].astype(np.float32) / 255


def compare(one: np.ndarray, two: np.ndarray) -> dict[str, float]:
    """Pair the rows (x1, y1, x2, y2, confidence, class) of both models and measure them."""
    one, two = one[one[:, 4] >= CONF], two[two[:, 4] >= CONF]
    left, box, conf, lost = list(range(len(two))), 0.0, 0.0, 0
    for row in one:
        near = [i for i in left if two[i][5] == row[5]]
        best = min(near, key=lambda i: float(np.abs(two[i][:4] - row[:4]).max()), default=None)
        if best is None or np.abs(two[best][:4] - row[:4]).max() > 5:
            lost += 1
            continue
        left.remove(best)
        box = max(box, float(np.abs(two[best][:4] - row[:4]).max()))
        conf = max(conf, float(abs(two[best][4] - row[4])))
    return {"items": len(one), "unmatched": lost + len(left), "box_px": box, "conf": conf}


def sample_photos(count: int) -> list[Path]:
    folder = PROCESSED / "detector"
    lines = (folder / "test.txt").read_text(encoding="utf-8").split()
    return [folder / line for line in random.Random(0).sample(lines, min(count, len(lines)))]


def check(weights: Path, onnx: Path, photos: list[Path], side: int) -> dict[str, Any]:
    """Run both models on the same photos."""
    import onnxruntime
    import torch
    from ultralytics import YOLO

    model = YOLO(weights).model.float().eval()
    model.end2end = True
    session = onnxruntime.InferenceSession(str(onnx), providers=["CPUExecutionProvider"])
    name = session.get_inputs()[0].name
    rows = []
    for path in photos:
        photo = cv2.imread(str(path))
        if photo is None:
            raise SystemExit(f"{path} could not be read")
        image = square(photo, side)
        with torch.no_grad():
            result = model(torch.from_numpy(image))
        original = (result[0] if isinstance(result, tuple) else result)[0].numpy()
        rows.append(compare(original, session.run(None, {name: image})[0][0]))
    items = int(sum(row["items"] for row in rows))
    unmatched = int(sum(row["unmatched"] for row in rows))
    report = {
        "photos": len(rows),
        "items": items,
        "unmatched": unmatched,
        "max_box_diff_px": round(max(row["box_px"] for row in rows), 4),
        "max_conf_diff": round(max(row["conf"] for row in rows), 5),
    }
    report["same"] = (
        items > 0
        and unmatched <= items * MAX_UNMATCHED
        and report["max_box_diff_px"] <= MAX_BOX_DIFF_PX
        and report["max_conf_diff"] <= MAX_CONF_DIFF
    )
    return report


def export(weights: Path, side: int) -> Path:
    """Returns the new ONNX file, which lies next to the weights."""
    from ultralytics import YOLO

    return Path(YOLO(weights).export(format="onnx", imgsz=side, opset=17, nms=False, device="cpu"))


def side_of(weights: Path) -> int:
    """The photo size of the training. It is in args.yaml, in the folder of the run."""
    settings = weights.resolve().parents[1] / "args.yaml"
    if not settings.exists():
        raise SystemExit(f"{settings} is missing: give the photo size with --imgsz")
    return int(yaml.safe_load(settings.read_text(encoding="utf-8"))["imgsz"])


def main() -> None:
    parser = argparse.ArgumentParser(description="Export the detector to ONNX and check it")
    parser.add_argument("weights", type=Path)
    parser.add_argument("--to", type=Path, default=MODELS / "detector")
    parser.add_argument("--imgsz", type=int, help="default: as in training")
    parser.add_argument("--photos", type=int, default=20)
    parser.add_argument("--score", action="store_true", help="test the ONNX file on all photos")
    args = parser.parse_args()

    args.imgsz = args.imgsz or side_of(args.weights)
    onnx = export(args.weights, args.imgsz)
    report = check(args.weights, onnx, sample_photos(args.photos), args.imgsz)
    print(json.dumps(report, indent=2))
    if not report["same"]:
        raise SystemExit("The ONNX model finds other items than the original. It was not kept.")

    target = args.to / "model.onnx"
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(onnx, target)
    data = target.read_bytes()
    note: dict[str, Any] = {
        "made": datetime.now(UTC).isoformat(timespec="seconds"),
        "weights_sha256": hashlib.sha256(args.weights.read_bytes()).hexdigest(),
        "imgsz": args.imgsz,
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "parity": report,
    }
    if args.score:
        note["test"] = evaluate("export", target, "cpu", imgsz=args.imgsz, batch=1, workers=0)
    place = REPORTS / "ML-03" / "export.json"
    place.parent.mkdir(parents=True, exist_ok=True)
    place.write_text(json.dumps(note, indent=2) + "\n", encoding="utf-8", newline="\n")
    shown = target.relative_to(REPO) if target.is_relative_to(REPO) else target
    print(f"{shown}: sha256 {note['sha256']}")


if __name__ == "__main__":
    main()
