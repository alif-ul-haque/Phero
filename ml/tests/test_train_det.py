import subprocess
import sys
import time
import zipfile
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from phero_ml import kaggle
from phero_ml.train_det import PLANS, STAGES, exam_lists, recipe, scores, state_of


def make_run(run: Path, state: str) -> None:
    (run / "weights").mkdir(parents=True)
    if state != "new":
        (run / "weights" / "last.pt").write_text("last")
        (run / "weights" / "best.pt").write_text("best")
    if state == "finished":
        (run / "finished.json").write_text("{}")


@pytest.mark.parametrize("state", ["new", "stopped", "finished"])
def test_state_of_a_run(tmp_path: Path, state: str) -> None:
    make_run(tmp_path, state)
    assert state_of(tmp_path) == state


def test_recipe_follows_the_build_plan() -> None:
    settings = recipe()
    assert settings["model"] == "yolo26s.pt"
    assert (settings["imgsz"], settings["epochs"], settings["patience"]) == (640, 40, 10)
    assert settings["flipud"] == settings["fliplr"] == 0.5


def test_stage_2_differs_only_where_we_want_it() -> None:
    first, second = recipe("merged"), recipe("mats640")
    assert {key for key in first if first[key] != second[key]} == {"degrees", "perspective"}
    larger = recipe("mats960")
    assert {key for key in larger if larger[key] != second[key]} == {"imgsz", "batch"}


def test_every_plan_belongs_to_one_stage() -> None:
    assert sorted(name for names in STAGES.values() for name in names) == sorted(PLANS)


def test_scores_name_the_right_class() -> None:
    box = SimpleNamespace(
        map50=0.81234, map=0.5, mp=0.9, mr=0.7, ap_class_index=[0, 5], ap50=[0.9, 0.4]
    )
    report = scores(SimpleNamespace(box=box), {0: "sachet_packet", 1: "film", 5: "other_hard"})
    assert report["map50"] == 0.8123
    assert report["ap50_per_class"] == {"sachet_packet": 0.9, "other_hard": 0.4}


def test_exam_is_scored_together_and_per_dataset(tmp_path: Path) -> None:
    lines = ["./images/coxpwd/1.jpg", "./images/bwisd/2.jpg", "./images/coxpwd/3.jpg"]
    (tmp_path / "test.txt").write_text("\n".join(lines) + "\n")
    lists = exam_lists(tmp_path)
    assert lists == {"all": lines, "coxpwd": [lines[0], lines[2]], "bwisd": [lines[1]]}


def test_mats_are_an_exam_of_their_own(tmp_path: Path) -> None:
    (tmp_path / "test.txt").write_text("./images/coxpwd/1.jpg\n")
    (tmp_path / "mats_test.txt").write_text("./images/mats/test-00000.jpg\n")
    lists = exam_lists(tmp_path)
    assert lists["mats"] == ["./images/mats/test-00000.jpg"]
    assert lists["all"] == ["./images/coxpwd/1.jpg"]


def test_progress_line(tmp_path: Path) -> None:
    run = tmp_path / "merged"
    run.mkdir()
    assert "first epoch" in kaggle.progress(run, 40)
    (run / "results.csv").write_text(
        "epoch,time,metrics/mAP50(B)\n1,300,0.2\n2,600,0.45\n", encoding="utf-8"
    )
    line = kaggle.progress(run, 40)
    assert line == "merged: epoch 2/40, mAP50 0.450, at most 190 min left"


@pytest.fixture
def runs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = tmp_path / "runs"
    monkeypatch.setattr(kaggle, "RUNS", folder)
    monkeypatch.setattr(kaggle, "ML", tmp_path)
    monkeypatch.setattr(kaggle, "REPORTS", tmp_path / "reports")
    monkeypatch.setattr(kaggle, "PROCESSED", tmp_path / "processed")
    return folder


def fake_training(monkeypatch: pytest.MonkeyPatch, code: str) -> list[tuple[str, int, float]]:
    """Replace the training by a small program. Returns (name, card, start time)."""
    started: list[tuple[str, int, float]] = []
    popen = subprocess.Popen

    def run(command: list[str], **options: object) -> object:
        started.append((command[3], int(command[-1]), time.monotonic()))
        return popen([sys.executable, "-c", code], **options)  # type: ignore[call-overload]

    monkeypatch.setattr(subprocess, "Popen", run)
    return started


def test_two_cards_train_at_the_same_time(runs: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    started = fake_training(monkeypatch, "import time; time.sleep(1)")
    assert kaggle.train_all(STAGES[1], cards=2, max_hours=1, every_s=0.1)
    assert [(name, card) for name, card, _ in started] == [("merged", 0), ("baseline", 1)]
    assert started[1][2] - started[0][2] < 0.9


def test_one_card_trains_one_after_the_other(runs: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    started = fake_training(monkeypatch, "import time; time.sleep(1)")
    assert kaggle.train_all(STAGES[1], cards=1, max_hours=1, every_s=0.1)
    assert [(name, card) for name, card, _ in started] == [("merged", 0), ("baseline", 0)]
    assert started[1][2] - started[0][2] >= 1


def test_finished_model_is_not_trained_again(runs: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    make_run(runs / "merged", "finished")
    started = fake_training(monkeypatch, "pass")
    assert kaggle.train_all(STAGES[1], cards=2, max_hours=1, every_s=0.1)
    assert [name for name, _, _ in started] == ["baseline"]


def test_failed_training_is_shown(
    runs: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fake_training(monkeypatch, "raise SystemExit('card is on fire')")
    assert not kaggle.train_all(STAGES[1], cards=2, max_hours=1, every_s=0.1)
    assert "card is on fire" in capsys.readouterr().out


def test_training_stops_before_the_session_ends(
    runs: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_training(monkeypatch, "import time; time.sleep(60)")
    before = time.monotonic()
    assert not kaggle.train_all(STAGES[1], cards=2, max_hours=0.3 / 3600, every_s=0.1)
    assert time.monotonic() - before < 10


def test_pack_keeps_what_is_needed_to_go_on(runs: Path, tmp_path: Path) -> None:
    make_run(runs / "merged", "stopped")
    make_run(runs / "baseline", "finished")
    kaggle.pack(STAGES[1], tmp_path / "out.zip")
    names = zipfile.ZipFile(tmp_path / "out.zip").namelist()
    assert "runs/merged/weights/last.pt" in names
    assert "runs/baseline/weights/best.pt" in names
    assert "runs/baseline/weights/last.pt" not in names


def test_whole_kaggle_run(runs: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Everything except the real training: two cards, both models, their exams, one zip."""
    code = (
        "import sys, pathlib; run = pathlib.Path('runs') / sys.argv[1];"
        "(run / 'weights').mkdir(parents=True); (run / 'weights' / 'last.pt').touch();"
        "(run / 'weights' / 'best.pt').touch(); (run / 'finished.json').write_text('{}')"
    )
    popen = subprocess.Popen
    exams = []

    def fake_popen(command: list[str], **options: Any) -> Any:
        return popen([sys.executable, "-c", code, command[3]], **options)

    def fake_run(command: list[str], **options: Any) -> Any:
        exams.append(command[3:])
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(subprocess, "Popen", fake_popen)
    monkeypatch.setattr(subprocess, "run", fake_run)
    cuda = SimpleNamespace(device_count=lambda: 2)
    monkeypatch.setitem(sys.modules, "torch", SimpleNamespace(cuda=cuda))
    yolo = SimpleNamespace(YOLO=lambda model: None, settings={})
    monkeypatch.setitem(sys.modules, "ultralytics", yolo)
    monkeypatch.setattr(sys, "argv", ["kaggle", "--out", str(tmp_path)])
    monkeypatch.setattr(kaggle, "EVERY_S", 0.1)
    monkeypatch.chdir(tmp_path)

    assert kaggle.main() == 0
    assert exams == [[name, "--step", "test", "--device", "0"] for name in ("merged", "baseline")]
    names = zipfile.ZipFile(tmp_path / "phero_det_stage1.zip").namelist()
    assert {"runs/merged/weights/best.pt", "runs/baseline/weights/best.pt"} <= set(names)


def test_kaggle_run_without_a_card_explains_what_to_do(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cuda = SimpleNamespace(device_count=lambda: 0)
    monkeypatch.setitem(sys.modules, "torch", SimpleNamespace(cuda=cuda))
    monkeypatch.setattr(sys, "argv", ["kaggle"])
    assert kaggle.main() == 1
    assert "GPU T4 x2" in capsys.readouterr().out
