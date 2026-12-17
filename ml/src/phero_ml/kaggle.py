"""Train both models of a stage on Kaggle in one go and pack the results (ML-02, ML-03).

    python -m phero_ml.kaggle --stage 2

With two graphics cards both models train at the same time, with one card one after the other.
Kaggle ends a session after 12 hours and then throws everything away, so we stop before that.
"""

import argparse
import csv
import os
import subprocess
import sys
import time
import zipfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import IO

from phero_ml.paths import PROCESSED, REPO, REPORTS
from phero_ml.train_det import RUNS, STAGES, recipe, report_file, state_of

ML = REPO / "ml"
EVERY_S = 120.0  # Time between two progress reports.


@dataclass
class Job:
    name: str
    process: subprocess.Popen[bytes]
    log: IO[bytes]


def start(name: str, card: int) -> Job:
    RUNS.mkdir(parents=True, exist_ok=True)
    log = (RUNS / f"{name}.log").open("ab")
    command = [sys.executable, "-m", "phero_ml.train_det", name, "--step", "train"]
    process = subprocess.Popen(
        [*command, "--device", str(card)], cwd=ML, stdout=log, stderr=subprocess.STDOUT
    )
    return Job(name, process, log)


def progress(run: Path, epochs: int) -> str:
    """One line for a person: how far, how good, how long still."""
    results = run / "results.csv"
    rows = []
    if results.exists():
        with results.open(encoding="utf-8", newline="") as file:
            rows = [{k.strip(): v for k, v in row.items()} for row in csv.DictReader(file)]
    if not rows:
        return f"{run.name}: first epoch is running"
    done, score = len(rows), float(rows[-1]["metrics/mAP50(B)"])
    left = float(rows[-1]["time"]) / done * (epochs - done) / 60
    return f"{run.name}: epoch {done}/{epochs}, mAP50 {score:.3f}, at most {left:.0f} min left"


def train_all(
    names: Sequence[str], cards: int, max_hours: float, every_s: float | None = None
) -> bool:
    """Train every model that is not finished. False when one failed or the time was up."""
    waiting = [name for name in names if state_of(RUNS / name) != "finished"]
    running: dict[int, Job] = {}
    deadline = time.monotonic() + max_hours * 3600
    good = True
    while waiting or running:
        for card in range(cards):
            if card not in running and waiting:
                running[card] = start(waiting.pop(0), card)
                print(f"{running[card].name}: started on card {card}", flush=True)
        time.sleep(every_s or EVERY_S)
        for card, job in list(running.items()):
            print(progress(RUNS / job.name, recipe(job.name)["epochs"]), flush=True)
            if (code := job.process.poll()) is None:
                continue
            job.log.close()
            del running[card]
            if code != 0:
                good = False
                tail = (RUNS / f"{job.name}.log").read_text(encoding="utf-8", errors="replace")
                print(f"{job.name}: FAILED\n{tail[-3000:]}", flush=True)
        if time.monotonic() > deadline and (running or waiting):
            print("Time is up. Stopping: the last finished epoch is saved.", flush=True)
            for job in running.values():
                job.process.terminate()
                job.process.wait()
                job.log.close()
            return False
    return good


def pack(names: Sequence[str], target: Path) -> list[str]:
    """Everything we need later, without the photos."""
    files: dict[str, Path] = {}
    for name in names:
        run = RUNS / name
        wanted = ["weights/best.pt", "results.csv", "results.png", "args.yaml", "finished.json"]
        if state_of(run) == "stopped":
            wanted.append("weights/last.pt")  # Needed to go on with the training.
        files |= {f"runs/{name}/{part}": run / part for part in wanted}
        files[f"runs/{name}.log"] = RUNS / f"{name}.log"
        report = report_file(name)
        files[f"reports/{report.parent.name}/{report.name}"] = report
    for made in ("ML-01/stats.json", "ML-03/mats.json"):
        files[f"reports/{made}"] = REPORTS / made
    files["manifest.csv"] = PROCESSED / "detector" / "manifest.csv"
    found = {inside: path for inside, path in files.items() if path.exists()}
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as bundle:
        for inside, path in found.items():
            bundle.write(path, inside)
    return list(found)


def main() -> int:
    import torch

    parser = argparse.ArgumentParser(description="Train both detectors on Kaggle.")
    parser.add_argument("--stage", type=int, choices=STAGES, default=1)
    parser.add_argument("--max-hours", type=float, default=10.0)
    parser.add_argument("--out", type=Path, default=Path("/kaggle/working"))
    args = parser.parse_args()
    names = STAGES[args.stage]
    cards = torch.cuda.device_count()
    if cards == 0:
        print("No graphics card. Choose Settings > Accelerator > GPU T4 x2 and run again.")
        return 1
    from ultralytics import YOLO, settings

    settings.update({"sync": False})
    os.chdir(ML)
    YOLO(recipe(names[0])["model"])  # Download once, before two processes want the same file.

    good = train_all(names, cards, args.max_hours)
    for name in names:
        if state_of(RUNS / name) == "finished":  # One after the other: they share files.
            command = [sys.executable, "-m", "phero_ml.train_det", name, "--step", "test"]
            good &= subprocess.run([*command, "--device", "0"], cwd=ML).returncode == 0
    print("packed:", *pack(names, args.out / f"phero_det_stage{args.stage}.zip"), sep="\n  ")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
