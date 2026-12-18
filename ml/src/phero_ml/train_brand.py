"""Train the brand model (ML-04, FR-BRD-01).

    python -m phero_ml.train_brand test                 # cross test: scores for our report
    python -m phero_ml.train_brand test --no-clean      # the same without clean product photos
    python -m phero_ml.train_brand report               # count again, without training
    python -m phero_ml.train_brand final                # train on everything, for the app

There are too few packs per brand for one fixed test set. `test` therefore trains five models. Each
one is tested on a fifth of the packs that it has never seen, so every pack is tested once.
"""

import argparse
import json
import platform
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from numpy.typing import NDArray

from phero_ml.brands import CLASSES, Pack, Photo, crops, download, folds, read_clean, read_street
from phero_ml.paths import REPO, REPORTS
from phero_ml.train_det import pick_device

Array = NDArray[Any]

RUNS = REPO / "ml" / "runs" / "brand"
SIDE = 224
GREY = 114
MEAN = np.array([0.485, 0.456, 0.406], np.float32)  # Of ImageNet, where the model comes from.
STD = np.array([0.229, 0.224, 0.225], np.float32)

RECIPE: dict[str, Any] = {
    "model": "efficientnet_v2_s",
    "epochs": 16,
    "head_only_epochs": 2,
    "photos_per_epoch": 3200,
    "batch": 64,
    "lr": 1e-3,
    "weight_decay": 0.05,
    "label_smoothing": 0.1,
    "other_share": 0.4,  # Part of every epoch that shows none of our brands.
    "seed": 0,
}


def square(crop: Photo, side: int = SIDE) -> Photo:
    """The whole pack in a grey square. The app does the same."""
    height, width = crop.shape[:2]
    scale = side / max(height, width)
    size = (max(1, round(width * scale)), max(1, round(height * scale)))
    small = cv2.resize(crop, size, interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR)
    canvas = np.full((side, side, 3), GREY, np.uint8)
    top, left = (side - size[1]) // 2, (side - size[0]) // 2
    canvas[top : top + size[1], left : left + size[0]] = small
    return canvas


def varied(crop: Photo, mask: Photo, rng: np.random.Generator, side: int = SIDE) -> Photo:
    """The same pack as another photo could show it. Never mirrored: logos are not."""
    height, width = crop.shape[:2]
    if rng.random() < 0.3:  # A small pack far away.
        small = rng.uniform(0.25, 0.8)
        size = (max(8, int(width * small)), max(8, int(height * small)))
        crop = cv2.resize(crop, size, interpolation=cv2.INTER_AREA).astype(np.uint8)
        crop = cv2.resize(crop, (width, height)).astype(np.uint8)
    ground: Array = np.full((side, side, 3), rng.integers(0, 256, 3), np.float32)
    if rng.random() < 0.7:
        cells = int(rng.integers(2, 40))
        spots = rng.normal(0, 35, (cells, cells, 1)).astype(np.float32)
        ground += cv2.resize(spots, (side, side), interpolation=cv2.INTER_CUBIC)[:, :, None]
    # Packs lie on the mat in every direction.
    angle = rng.uniform(-180, 180) if rng.random() < 0.7 else rng.uniform(-20, 20)
    scale = side / max(height, width) * rng.uniform(0.75, 1.35)
    turn = cv2.getRotationMatrix2D((width / 2, height / 2), angle, scale)
    turn[:, :2] = turn[:, :2] @ (np.eye(2) + rng.uniform(-0.15, 0.15, (2, 2)))
    middle = turn[:, :2] @ (width / 2, height / 2)
    turn[:, 2] = side / 2 - middle + rng.uniform(-0.1, 0.1, 2) * side
    shown = mask if rng.random() < 0.6 else np.full_like(mask, 255)
    picture: Array = cv2.warpAffine(crop, turn, (side, side)).astype(np.float32)
    alpha = cv2.warpAffine(shown, turn, (side, side)).astype(np.float32)[:, :, None] / 255
    picture = picture * alpha + ground * (1 - alpha)
    # Light and colour of another phone.
    picture = picture * rng.uniform(0.6, 1.35) * rng.uniform(0.88, 1.12, 3).astype(np.float32)
    grey = picture.mean(axis=2, keepdims=True)
    picture = grey + (picture - grey) * rng.uniform(0.6, 1.3)
    picture = (picture - 128) * rng.uniform(0.7, 1.25) + 128
    for _ in range(int(rng.integers(0, 3))):  # Something lies on the pack.
        w, h = rng.integers(side // 12, side // 3, 2)
        x, y = rng.integers(0, side - w), rng.integers(0, side - h)
        picture[y : y + h, x : x + w] = rng.integers(0, 256, 3)
    if rng.random() < 0.2:
        picture = cv2.GaussianBlur(picture, (0, 0), float(rng.uniform(0.5, 1.8)))
    return np.clip(picture, 0, 255).astype(np.uint8)


def batch_of(pictures: Sequence[Photo]) -> Array:
    """Pictures as the model takes them: RGB, around zero, channels first."""
    rgb = np.stack(pictures)[:, :, :, ::-1].astype(np.float32) / 255
    return np.ascontiguousarray(((rgb - MEAN) / STD).transpose(0, 3, 1, 2))


def draw(packs: Sequence[Pack], count: int, other: float, rng: np.random.Generator) -> list[int]:
    """Choose photos for an epoch: every brand equally often, and then every pack equally often."""
    by_class: dict[int, dict[str, list[int]]] = {}
    for index, pack in enumerate(packs):
        by_class.setdefault(pack.cls, {}).setdefault(pack.number, []).append(index)
    classes = sorted(by_class)
    share = np.array([other if c == 0 else (1 - other) / (len(CLASSES) - 1) for c in classes])
    chosen = []
    for cls in rng.choice(classes, count, p=share / share.sum()):
        groups = list(by_class[int(cls)].values())
        group = groups[rng.integers(len(groups))]
        chosen.append(group[rng.integers(len(group))])
    return chosen


def build(name: str) -> Any:
    """A model that knows ImageNet, with a new last layer for our classes."""
    import torch
    import torchvision

    model = torchvision.models.get_model(name, weights="DEFAULT")
    last = model.classifier[-1]
    model.classifier[-1] = torch.nn.Linear(last.in_features, len(CLASSES))
    return model


def fit(
    packs: Sequence[Pack], pictures: Sequence[tuple[Photo, Photo]], recipe: dict[str, Any], on: str
) -> Any:
    import torch

    torch.manual_seed(recipe["seed"])
    rng = np.random.default_rng(recipe["seed"])
    model = build(recipe["model"]).to(on)
    head = {id(p) for p in model.classifier[-1].parameters()}
    slow = [p for p in model.parameters() if id(p) not in head]
    fast = [p for p in model.parameters() if id(p) in head]
    lr, epochs, size = recipe["lr"], recipe["epochs"], recipe["batch"]
    steps = recipe["photos_per_epoch"] // size
    optimizer = torch.optim.AdamW(
        [{"params": slow, "lr": lr * 0.3}, {"params": fast, "lr": lr}],
        weight_decay=recipe["weight_decay"],
    )
    warm = recipe["head_only_epochs"] * steps
    total = epochs * steps

    def speed(step: int) -> float:
        if step < warm:
            return 1.0
        return 0.02 + 0.49 * (1 + float(np.cos(np.pi * (step - warm) / (total - warm))))

    schedule = torch.optim.lr_scheduler.LambdaLR(optimizer, speed)
    loss_of = torch.nn.CrossEntropyLoss(label_smoothing=recipe["label_smoothing"])
    with ThreadPoolExecutor(8) as pool:
        for epoch in range(epochs):
            model.train()
            for p in slow:
                p.requires_grad = epoch >= recipe["head_only_epochs"]
            order = draw(packs, steps * size, recipe["other_share"], rng)
            seeds = rng.integers(0, 2**62, len(order))
            jobs = [
                pool.submit(varied, *pictures[i], np.random.default_rng(seed))
                for i, seed in zip(order, seeds, strict=True)
            ]
            losses = []
            for start in range(0, len(order), size):
                part = order[start : start + size]
                x = torch.from_numpy(batch_of([j.result() for j in jobs[start : start + size]]))
                y = torch.tensor([packs[i].cls for i in part])
                with torch.autocast(on.split(":")[0], dtype=torch.bfloat16):
                    loss = loss_of(model(x.to(on)), y.to(on))
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()
                schedule.step()
                losses.append(float(loss.detach()))
            print(f"  epoch {epoch + 1}/{epochs}: loss {np.mean(losses):.3f}", flush=True)
    return model.eval()


def scores_of(model: Any, pictures: Sequence[tuple[Photo, Photo]], on: str) -> Array:
    """One row per photo, one number per class, before they become probabilities."""
    import torch

    rows = []
    with torch.no_grad():
        for start in range(0, len(pictures), 64):
            part = batch_of([square(crop) for crop, _ in pictures[start : start + 64]])
            rows.append(model(torch.from_numpy(part).to(on)).float().cpu().numpy())
    return np.concatenate(rows)


def chances(scores: Array, temperature: float = 1.0) -> Array:
    scores = scores / temperature
    powers = np.exp(scores - scores.max(axis=1, keepdims=True))
    result: Array = powers / powers.sum(axis=1, keepdims=True)
    return result


def best_temperature(scores: Array, truth: Array) -> float:
    """Makes the confidence honest: of all answers with 80%, about 80% should be right."""
    tries = np.geomspace(0.2, 5, 200)
    rows = np.arange(len(truth))
    losses = [-np.log(chances(scores, t)[rows, truth] + 1e-12).mean() for t in tries]
    return float(tries[int(np.argmin(losses))])


def calibration_error(sure: Array, right: Array, bins: int = 15) -> float:
    """ECE: the usual distance between how sure the model is and how often it is right."""
    return float(
        sum(
            row["photos"] * abs(row["conf"] - row["right"])
            for row in reliability(sure, right, bins)
        )
        / len(sure)
    )


def reliability(sure: Array, right: Array, bins: int = 15) -> list[dict[str, float]]:
    """The points of a reliability diagram: per confidence band, how sure and how often right."""
    place = np.minimum((sure * bins).astype(int), bins - 1)
    return [
        {
            "from": round(b / bins, 4),
            "to": round((b + 1) / bins, 4),
            "photos": int((place == b).sum()),
            "conf": float(sure[place == b].mean()),
            "right": float(right[place == b].mean()),
        }
        for b in range(bins)
        if (place == b).any()
    ]


def report_on(packs: Sequence[Pack], chance: Array, conf_min: float) -> dict[str, Any]:
    """How good the answers are for the packs of one source."""
    truth = np.array([pack.cls for pack in packs])
    answer, sure = chance.argmax(1), chance.max(1)
    branded, named = truth > 0, (answer > 0) & (sure >= conf_min)
    f1 = []
    per_brand = {}
    for cls, brand in enumerate(CLASSES):
        if cls == 0 or not (truth == cls).any():
            continue
        hit = int(((answer == cls) & (truth == cls)).sum())
        f1.append(2 * hit / int((answer == cls).sum() + (truth == cls).sum()))
        mine = truth == cls
        per_brand[brand] = {
            "photos": int(mine.sum()),
            "packs": len({p.number for p, m in zip(packs, mine, strict=True) if m}),
            "named_right": int((named & mine & (answer == cls)).sum()),
            "named_wrong": int((named & mine & (answer != cls)).sum()),
            "others_called_this": int((named & ~mine & (answer == cls)).sum()),
        }
    right = named & (answer == truth)
    return {
        "branded_photos": int(branded.sum()),
        "top1_on_branded": round(float((answer == truth)[branded].mean()), 4),
        "macro_f1": round(float(np.mean(f1)), 4),
        "ece": round(calibration_error(sure, answer == truth), 4),
        "at_95_precision": coverage_at(0.95, truth, answer, sure),
        "at_conf_min": {
            "conf_min": conf_min,
            "branded_named_right": int(right.sum()),
            "branded_named_wrong": int((named & branded & ~right).sum()),
            "branded_left_unknown": int((branded & ~named).sum()),
            "other_photos": int((~branded).sum()),
            "other_given_a_brand": int((named & ~branded).sum()),
        },
        "per_brand": per_brand,
        "confusion": confusion(truth, answer),
    }


def confusion(truth: Array, answer: Array) -> dict[str, dict[str, int]]:
    """For every true class: how often the top answer was each class. Zeros are left out."""
    table: dict[str, dict[str, int]] = {}
    for true, said in zip(truth.tolist(), answer.tolist(), strict=True):
        row = table.setdefault(CLASSES[true], {})
        row[CLASSES[said]] = row.get(CLASSES[said], 0) + 1
    return {true: dict(sorted(row.items())) for true, row in sorted(table.items())}


def coverage_at(precision: float, truth: Array, answer: Array, sure: Array) -> dict[str, float]:
    """How many branded packs get their name if at most 5% of all given names may be wrong?"""
    named = np.flatnonzero(answer > 0)
    named = named[np.argsort(-sure[named], kind="stable")]
    right = (answer == truth)[named].cumsum()
    good = np.flatnonzero(right / np.arange(1, len(named) + 1) >= precision)
    if not len(good):
        return {"precision": precision, "coverage": 0.0, "conf": 1.0}
    last = int(good[-1])
    return {
        "precision": precision,
        "coverage": round(float(right[last] / (truth > 0).sum()), 4),
        "conf": round(float(sure[named[last]]), 4),
    }


def cross_test(recipe: dict[str, Any], on: str, *, clean: bool, parts: int = 5) -> Array:
    """Train on four fifths, test on the last fifth, five times. One row of scores per pack."""
    street, shop = read_street(), read_clean()
    download(shop)
    packs = street + shop
    part = np.array(folds(packs, parts))
    pictures = crops(packs)
    scores = np.zeros((len(packs), len(CLASSES)), np.float32)
    for number in range(parts):
        learn = [
            i for i, pack in enumerate(packs) if part[i] != number and (clean or pack in street)
        ]
        print(f"part {number + 1}/{parts}: {len(learn)} photos to learn from", flush=True)
        model = fit([packs[i] for i in learn], [pictures[i] for i in learn], recipe, on)
        exam = np.flatnonzero(part == number)
        scores[exam] = scores_of(model, [pictures[i] for i in exam], on)
    return scores


def calibrated(scores: Array, packs: Sequence[Pack], parts: int = 5) -> Array:
    """Probabilities. The temperature for a part comes from the others, which did not see it."""
    part = np.array(folds(packs, parts))
    truth = np.array([pack.cls for pack in packs])
    chance = np.zeros_like(scores)
    for number in range(parts):
        mine = part == number
        chance[mine] = chances(scores[mine], best_temperature(scores[~mine], truth[~mine]))
    return chance


def judge(scores: Array) -> dict[str, Any]:
    """The report on the scores of `cross_test`, apart for street and clean photos."""
    packs = read_street() + read_clean()
    truth = np.array([pack.cls for pack in packs])
    chance = calibrated(scores, packs)
    result: dict[str, Any] = {"temperature": round(best_temperature(scores, truth), 4)}
    for source in ("street", "clean"):
        own = np.array([pack.source == source for pack in packs])
        result[source] = report_on([p for p in packs if p.source == source], chance[own], 0.70)
        raw = chances(scores[own])
        hit = raw.argmax(1) == truth[own]
        result[source]["ece_before"] = round(calibration_error(raw.max(1), hit), 4)
        after = chance[own]
        result[source]["reliability"] = {
            "before": rounded(reliability(raw.max(1), hit)),
            "after": rounded(reliability(after.max(1), after.argmax(1) == truth[own])),
        }
    return result


def rounded(rows: list[dict[str, float]]) -> list[dict[str, float]]:
    return [{key: round(value, 4) for key, value in row.items()} for row in rows]


def describe(recipe: dict[str, Any], on: str, *, clean: bool) -> dict[str, Any]:
    import torch
    import torchvision

    return {
        "recipe": recipe,
        "learns_from_clean_photos": clean,
        "device": on,
        "versions": {
            "python": platform.python_version(),
            "torch": torch.__version__,
            "torchvision": torchvision.__version__,
        },
    }


def write(report: dict[str, Any], target: Path) -> None:
    text = json.dumps(report, indent=2)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text + "\n", encoding="utf-8", newline="\n")
    print(text)


def main() -> None:
    parser = argparse.ArgumentParser(description="Train the brand model.")
    parser.add_argument("step", choices=("test", "report", "final"))
    parser.add_argument("--model", default=RECIPE["model"])
    parser.add_argument("--no-clean", action="store_true", help="learn from street photos only")
    parser.add_argument("--device")
    parser.add_argument("--to", type=Path)
    args = parser.parse_args()

    clean = not args.no_clean
    name = f"cross_{args.model}{'' if clean else '_street_only'}"
    target = args.to or REPORTS / "ML-04" / f"{name}.json"
    if args.step == "report":
        with np.load(RUNS / f"{name}.npz") as saved:
            report = json.loads(target.read_text(encoding="utf-8")) | judge(saved["scores"])
        write(report, target)
        return

    on = pick_device(args.device)
    on = f"cuda:{on}" if on.isdigit() else on
    recipe = RECIPE | {"model": args.model}
    RUNS.mkdir(parents=True, exist_ok=True)
    if args.step == "test":
        scores = cross_test(recipe, on, clean=clean)
        np.savez_compressed(RUNS / f"{name}.npz", scores=scores)
        write(describe(recipe, on, clean=clean) | judge(scores), target)
        return

    import torch

    packs = read_street() + (read_clean() if clean else [])
    download([pack for pack in packs if pack.source == "clean"])
    model = fit(packs, crops(packs), recipe, on)
    torch.save({"recipe": recipe, "weights": model.cpu().state_dict()}, RUNS / "final.pt")
    print(RUNS / "final.pt")


if __name__ == "__main__":
    main()
