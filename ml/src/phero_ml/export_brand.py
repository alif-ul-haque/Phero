"""Turn the trained brand model into the ONNX file that the app loads (ML-04).

    python -m phero_ml.export_brand runs/brand/final.pt --scores reports/ML-04/cross_<model>.json

The temperature, which makes the confidence honest, comes from the cross test of the same recipe.
The file also holds the brand keys. It is only kept when it answers like the original.
"""

import argparse
import hashlib
import json
import time
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from phero_ml.brands import CLASSES, crops, read_clean, read_street
from phero_ml.fetch_models import MODELS
from phero_ml.paths import REPO, REPORTS
from phero_ml.train_brand import SIDE, batch_of, build, square

MAX_DIFF = 1e-4  # Largest difference in a probability that is allowed.
THREADS = 2  # Like the app on a small server.
GROUP = 16  # The app sends the packs of a photo in groups of this size.


def export(model: Any, target: Path, temperature: float, classes: Sequence[str] = CLASSES) -> None:
    import onnx
    import torch

    target.parent.mkdir(parents=True, exist_ok=True)
    torch.onnx.export(
        model,
        (torch.zeros(2, 3, SIDE, SIDE),),
        str(target),
        input_names=["packs"],
        output_names=["scores"],
        opset_version=17,
        dynamic_axes={"packs": {0: "n"}, "scores": {0: "n"}},
        dynamo=False,
    )
    file = onnx.load(str(target))
    notes = {"classes": json.dumps(list(classes)), "temperature": f"{temperature:.4f}"}
    onnx.helper.set_model_props(file, notes)
    onnx.save(file, str(target))


def largest_difference(model: Any, file: Path, batch: np.ndarray) -> float:
    import onnxruntime
    import torch

    session = onnxruntime.InferenceSession(str(file), providers=["CPUExecutionProvider"])
    with torch.no_grad():
        one = torch.softmax(model(torch.from_numpy(batch)), 1).numpy()
    two = torch.softmax(torch.from_numpy(session.run(None, {"packs": batch})[0]), 1).numpy()
    return float(np.abs(one - two).max())


def seconds_per_pack(file: Path, batch: np.ndarray, rounds: int = 5) -> float:
    """Median time for one pack on the CPU, as the app runs the model."""
    import onnxruntime

    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = THREADS
    options.inter_op_num_threads = 1
    session = onnxruntime.InferenceSession(str(file), options, providers=["CPUExecutionProvider"])
    session.run(None, {"packs": batch[:GROUP]})  # The first run is always slow.
    times = []
    for _ in range(rounds):
        start = time.perf_counter()
        for at in range(0, len(batch), GROUP):
            session.run(None, {"packs": batch[at : at + GROUP]})
        times.append((time.perf_counter() - start) / len(batch))
    return float(np.median(times))


def main() -> None:
    import torch

    parser = argparse.ArgumentParser(description="Export the brand model to ONNX and check it")
    parser.add_argument("weights", type=Path)
    parser.add_argument("--scores", type=Path, required=True, help="report of the cross test")
    parser.add_argument("--to", type=Path, default=MODELS / "brand" / "model.onnx")
    parser.add_argument("--photos", type=int, default=40)
    args = parser.parse_args()

    trained = torch.load(args.weights, map_location="cpu", weights_only=True)
    scores = json.loads(args.scores.read_text(encoding="utf-8"))
    if scores["recipe"] != trained["recipe"]:
        raise SystemExit("The cross test used another recipe, so its temperature does not fit")
    model = build(trained["recipe"]["model"])
    model.load_state_dict(trained["weights"])
    model.eval()
    new = args.to.with_suffix(".new")
    export(model, new, scores["temperature"])

    packs = read_street() + read_clean()
    chosen = [packs[i] for i in np.random.default_rng(0).choice(len(packs), args.photos, False)]
    batch = batch_of([square(crop) for crop, _ in crops(chosen)])
    difference = largest_difference(model, new, batch)
    if difference > MAX_DIFF:
        raise SystemExit(f"The ONNX model answers differently: {difference}. It was not kept.")
    new.replace(args.to)

    data = args.to.read_bytes()
    note = {
        "made": datetime.now(UTC).isoformat(timespec="seconds"),
        "recipe": trained["recipe"],
        "temperature": scores["temperature"],
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "parity": {"photos": args.photos, "max_chance_diff": difference},
        "cpu_seconds_per_pack": {
            "median": round(seconds_per_pack(args.to, batch), 4),
            "threads": THREADS,
            "group": GROUP,
            "packs": args.photos,
        },
    }
    place = REPORTS / "ML-04" / "export.json"
    place.parent.mkdir(parents=True, exist_ok=True)
    place.write_text(json.dumps(note, indent=2) + "\n", encoding="utf-8", newline="\n")
    target = args.to.resolve()
    print(
        f"{target.relative_to(REPO) if target.is_relative_to(REPO) else target}: {note['sha256']}"
    )


if __name__ == "__main__":
    main()
