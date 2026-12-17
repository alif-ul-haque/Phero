"""Download the models the backend needs, as listed in ml/models/manifest.json.

    python -m phero_ml.fetch_models                # into ml/models/
    python -m phero_ml.fetch_models --to /models   # into another folder

Uses only the standard library and checks every file. Files that are already right are kept.
"""

import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

MODELS = Path(__file__).resolve().parents[2] / "models"
_CHUNK = 1 << 20


class ModelError(Exception):
    """A model could not be downloaded, or is not the one we expect."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while block := file.read(_CHUNK):
            digest.update(block)
    return digest.hexdigest()


def fetch(url: str, target: Path, *, sha256: str) -> bool:
    """Download one file unless the right one is there. Returns whether it was downloaded."""
    if target.is_file() and _sha256(target) == sha256:
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": "model-download-script/1.0"})
    with urllib.request.urlopen(request, timeout=60) as response, part.open("wb") as file:
        while block := response.read(_CHUNK):
            file.write(block)
    if _sha256(part) != sha256:
        part.unlink()
        raise ModelError(f"{target.name}: wrong checksum, the file was not kept")
    part.replace(target)
    return True


def fetch_all(manifest: Path, to: Path) -> None:
    """Every file of every model in the manifest, in a folder named like the model."""
    models = json.loads(manifest.read_text(encoding="utf-8"))["models"]
    for name, model in models.items():
        for file in model["files"]:
            new = fetch(file["url"], to / name / file["path"], sha256=file["sha256"])
            print(f"{name}/{file['path']}: {'downloaded' if new else 'already there'}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Download the models of the backend")
    parser.add_argument("--manifest", type=Path, default=MODELS / "manifest.json")
    parser.add_argument("--to", type=Path, default=MODELS)
    args = parser.parse_args()
    try:
        fetch_all(args.manifest, args.to)
    except (ModelError, OSError) as exc:
        sys.exit(f"error: {exc}")


if __name__ == "__main__":
    main()
