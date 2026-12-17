#!/usr/bin/env python3
"""Fetch ONNX model artifacts from ml/models/manifest.json and verify sha256 checksums."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import urllib.request
from pathlib import Path

CHUNK_SIZE = 1024 * 1024


def resolve_manifest(manifest_arg: str) -> Path:
    """Locate manifest.json relative to CWD or /app."""
    candidate = Path(manifest_arg)
    if candidate.is_file():
        return candidate
    app_candidate = Path("/app") / manifest_arg
    if app_candidate.is_file():
        return app_candidate
    raise FileNotFoundError(f"Model manifest not found: {manifest_arg}")


def sha256_file(path: Path) -> str:
    """Compute hex SHA-256 digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()


def download_and_verify(url: str, dest: Path, expected_sha256: str, expected_size: int | None) -> None:
    """Download URL to a temp file, verify size and sha256, and move into place."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest.with_name(f".{dest.name}.tmp")
    request = urllib.request.Request(url, headers={"User-Agent": "phero-model-fetcher/1.0"})
    digest = hashlib.sha256()
    written = 0

    try:
        with urllib.request.urlopen(request, timeout=120) as response, tmp_path.open("wb") as out:
            while chunk := response.read(CHUNK_SIZE):
                out.write(chunk)
                digest.update(chunk)
                written += len(chunk)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise

    if expected_size is not None and written != expected_size:
        tmp_path.unlink(missing_ok=True)
        raise ValueError(f"Size mismatch for {dest}: got {written} bytes, expected {expected_size}")

    actual_sha256 = digest.hexdigest()
    if actual_sha256 != expected_sha256:
        tmp_path.unlink(missing_ok=True)
        raise ValueError(
            f"SHA-256 mismatch for {dest}: got {actual_sha256}, expected {expected_sha256}"
        )

    tmp_path.replace(dest)


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch and verify Phero ONNX model artifacts.")
    parser.add_argument(
        "--manifest",
        default=os.environ.get("MODEL_MANIFEST", "ml/models/manifest.json"),
        help="Path to model manifest JSON.",
    )
    parser.add_argument(
        "--models-dir",
        default=os.environ.get("MODELS_DIR", "/models"),
        help="Target directory for downloaded model artifacts.",
    )
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Only verify existing files without downloading.",
    )
    args = parser.parse_args()

    manifest_path = resolve_manifest(args.manifest)
    models_dir = Path(args.models_dir)
    models_dir.mkdir(parents=True, exist_ok=True)

    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    models: dict[str, dict[str, object]] = payload.get("models", {})
    if not models:
        print(f"No models found in {manifest_path}", file=sys.stderr)
        return 1

    for model_name, meta in models.items():
        files = meta.get("files", [])
        if not isinstance(files, list):
            continue
        for entry in files:
            rel_path = str(entry["path"])
            url = str(entry["url"])
            expected_sha = str(entry["sha256"]).lower()
            expected_size = int(entry["size"]) if "size" in entry else None
            target = models_dir / model_name / rel_path

            if target.is_file() and sha256_file(target) == expected_sha:
                print(f"[ok] {model_name}/{rel_path} (sha256 verified)")
                continue

            if args.verify_only:
                print(f"[missing/invalid] {model_name}/{rel_path}", file=sys.stderr)
                return 1

            print(f"[fetch] {model_name}/{rel_path} <- {url}")
            download_and_verify(url, target, expected_sha, expected_size)
            print(f"[verified] {model_name}/{rel_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
