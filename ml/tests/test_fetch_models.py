import hashlib
import json
from pathlib import Path

import pytest

from phero_ml.fetch_models import MODELS, ModelError, fetch, fetch_all


def test_files_are_downloaded_once_and_repaired(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = tmp_path / "source.bin"
    source.write_bytes(b"weights")
    sha256 = hashlib.sha256(b"weights").hexdigest()
    file = {"path": "model.onnx", "url": source.as_uri(), "sha256": sha256}
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"models": {"tiny": {"files": [file]}}}), encoding="utf-8")
    target = tmp_path / "out" / "tiny" / "model.onnx"

    fetch_all(manifest, tmp_path / "out")
    assert target.read_bytes() == b"weights"
    fetch_all(manifest, tmp_path / "out")
    target.write_bytes(b"broken")
    fetch_all(manifest, tmp_path / "out")
    assert target.read_bytes() == b"weights"
    printed = capsys.readouterr().out
    assert printed.count("downloaded") == 2
    assert printed.count("already there") == 1


def test_a_wrong_file_is_never_kept(tmp_path: Path) -> None:
    source = tmp_path / "source.bin"
    source.write_bytes(b"something else")
    with pytest.raises(ModelError, match="wrong checksum"):
        fetch(source.as_uri(), tmp_path / "out" / "model.onnx", sha256="0" * 64)
    assert list((tmp_path / "out").iterdir()) == []


def test_every_model_in_git_has_a_fixed_version_a_licence_and_checksums() -> None:
    models = json.loads((MODELS / "manifest.json").read_text(encoding="utf-8"))["models"]
    for model in models.values():
        assert model["licence"]
        for file in model["files"]:
            assert len(file["sha256"]) == 64
            assert "/main/" not in file["url"]
