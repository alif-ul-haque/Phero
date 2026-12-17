"""Train the plastic detector (ML-02, ML-03).

    python -m phero_ml.train_det merged       # stage 1: all four datasets
    python -m phero_ml.train_det baseline     # stage 1: PlasticVision-BD only, for experiment E1
    python -m phero_ml.train_det mats640      # stage 2: all four datasets and artificial mats
    python -m phero_ml.train_det mats960      # stage 2: the same with larger photos

On Kaggle, `phero_ml.kaggle` starts both models of a stage. After a stop, run the same command
again: it goes on from the last finished epoch.
"""

import argparse
import json
import platform
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from phero_ml.paths import CONFIGS, PROCESSED, REPO, REPORTS

RUNS = REPO / "ml" / "runs"
DATA = PROCESSED / "detector"


@dataclass(frozen=True)
class Plan:
    recipe: str  # File in configs/.
    data: str  # Training set: <data>.yaml in data/processed/detector/.
    report: str  # Folder in ml/reports/.
    changes: dict[str, Any] = field(default_factory=dict)


PLANS = {
    "merged": Plan("det_stage1.yaml", "merged", "ML-02"),
    "baseline": Plan("det_stage1.yaml", "baseline", "ML-02"),
    "mats640": Plan("det_stage2.yaml", "mats", "ML-03"),
    "mats960": Plan("det_stage2.yaml", "mats", "ML-03", {"imgsz": 960, "batch": 8}),
}
STAGES = {1: ("merged", "baseline"), 2: ("mats640", "mats960")}


def pick_device(wanted: str | None = None) -> str:
    """The graphics card to train on. Training on the processor would take days."""
    import torch

    if wanted:
        return wanted
    if torch.cuda.is_available():
        return "0"
    if torch.xpu.is_available():
        return "xpu:0"
    raise SystemExit("No graphics card found. Use --device cpu only for a short test.")


def state_of(run: Path) -> str:
    """new, stopped or finished."""
    if (run / "finished.json").exists():
        return "finished"
    return "stopped" if (run / "weights" / "last.pt").exists() else "new"


def recipe(name: str = "merged") -> dict[str, Any]:
    plan = PLANS[name]
    settings: dict[str, Any] = yaml.safe_load((CONFIGS / plan.recipe).read_text(encoding="utf-8"))
    return settings | plan.changes


def report_file(name: str) -> Path:
    return REPORTS / PLANS[name].report / f"{name}.json"


def train(name: str, device: str, runs: Path = RUNS, **changes: Any) -> None:
    """Train one model, or go on with a stopped one. The best weights are in weights/best.pt."""
    from ultralytics import YOLO, settings

    settings.update({"sync": False})  # Do not send usage numbers to Ultralytics.
    run = runs / name
    state = state_of(run)
    if state == "finished":
        print(f"{name}: already trained")
        return
    started = datetime.now(UTC)
    if state == "stopped":
        model = YOLO(run / "weights" / "last.pt")
        model.train(resume=True, device=device)
    else:
        options = recipe(name) | changes
        model = YOLO(options.pop("model"))
        model.train(
            data=str(DATA / f"{PLANS[name].data}.yaml"),
            device=device,
            project=str(runs),
            name=name,
            exist_ok=True,
            **options,
        )
    minutes = (datetime.now(UTC) - started).total_seconds() / 60
    note = {"minutes_of_last_run": round(minutes, 1), "resumed": state == "stopped"}
    (run / "finished.json").write_text(json.dumps(note) + "\n", encoding="utf-8")


def scores(result: Any, classes: dict[int, str]) -> dict[str, Any]:
    """The numbers we report, from 0 to 1."""
    box = result.box
    return {
        "map50": round(float(box.map50), 4),
        "map50_95": round(float(box.map), 4),
        "precision": round(float(box.mp), 4),
        "recall": round(float(box.mr), 4),
        "ap50_per_class": {
            classes[int(index)]: round(float(value), 4)
            for index, value in zip(box.ap_class_index, box.ap50, strict=True)
        },
    }


def exam_lists(data: Path = DATA) -> dict[str, list[str]]:
    """The test photos: all real ones together, every dataset alone, and the artificial mats."""
    lines = (data / "test.txt").read_text(encoding="utf-8").splitlines()
    lists = {"all": lines}
    for line in lines:
        lists.setdefault(line.split("/")[2], []).append(line)
    if (mats := data / "mats_test.txt").exists():
        lists["mats"] = mats.read_text(encoding="utf-8").splitlines()
    return lists


def evaluate(name: str, weights: Path, device: str, **options: Any) -> dict[str, Any]:
    """Score a model on the test photos, which training never used."""
    from ultralytics import YOLO

    model = YOLO(weights)
    config = yaml.safe_load((DATA / "merged.yaml").read_text(encoding="utf-8"))
    report = {}
    for part, lines in exam_lists().items():
        photos = DATA / f"{name}_exam_{part}.txt"
        setup = DATA / f"{name}_exam_{part}.yaml"
        photos.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")
        setup.write_text(yaml.safe_dump(config | {"test": photos.name}), encoding="utf-8")
        try:
            result = model.val(data=str(setup), split="test", device=device, plots=False, **options)
        finally:
            photos.unlink()
            setup.unlink()
        report[part] = {"photos": len(lines)} | scores(result, config["names"])
    return report


def describe(name: str, run: Path, device: str) -> dict[str, Any]:
    """What somebody needs to repeat this training."""
    import torch
    import ultralytics

    rows = (run / "results.csv").read_text(encoding="utf-8").splitlines()
    card = "processor"
    if device.startswith("xpu"):
        card = torch.xpu.get_device_name(0)
    elif device != "cpu":
        card = torch.cuda.get_device_name(0)
    stats = json.loads((REPORTS / "ML-01" / "stats.json").read_text(encoding="utf-8"))
    mats = {}
    if PLANS[name].data == "mats":
        made = json.loads((REPORTS / "ML-03" / "mats.json").read_text(encoding="utf-8"))
        mats = {"mats_sha256": made["sha256"]}
    return {
        "name": name,
        "recipe": recipe(name),
        "epochs_done": len(rows) - 1,
        "training": json.loads((run / "finished.json").read_text(encoding="utf-8")),
        "training_set_sha256": stats["manifest_sha256"],
        **mats,
        "device": card,
        "versions": {
            "python": platform.python_version(),
            "torch": torch.__version__,
            "ultralytics": ultralytics.__version__,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Train the plastic detector.")
    parser.add_argument("name", choices=PLANS)
    parser.add_argument("--device", help="for example xpu:0, 0 (NVIDIA) or cpu")
    parser.add_argument("--step", choices=("train", "test", "both"), default="both")
    args = parser.parse_args()

    device = pick_device(args.device)
    run = RUNS / args.name
    if args.step != "test":
        train(args.name, device)
    if args.step == "train":
        return
    if state_of(run) != "finished":
        raise SystemExit(f"{args.name}: the training is not finished")
    options = {key: recipe(args.name)[key] for key in ("imgsz", "batch", "workers")}
    report = describe(args.name, run, device)
    best = run / "weights" / "best.pt"
    report["test"] = evaluate(args.name, best, device, **options)
    target = report_file(args.name)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
