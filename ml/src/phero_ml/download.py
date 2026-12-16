"""Download the public datasets, check them and unpack them into data/raw/<key>/.

    python -m phero_ml.download                  # all datasets
    python -m phero_ml.download coxpwd bwisd     # only these

Run it again after a lost connection: it continues where it stopped.
"""

import argparse
import hashlib
import shutil
import sys
import time
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

import yaml

from phero_ml.paths import CONFIGS, RAW

CHUNK = 1 << 20
HEADERS = {"User-Agent": "dataset-download-script/1.0"}
DONE = ".complete"


class DownloadError(Exception):
    """A dataset could not be downloaded, or is not what we expected."""


@dataclass(frozen=True)
class Source:
    key: str
    title: str
    page: str
    doi: str
    licence: str
    url: str
    size: int | None = None
    sha256: str | None = None
    files: int | None = None


def load_sources(path: Path = CONFIGS / "datasets.yaml") -> dict[str, Source]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return {key: Source(key=key, **row) for key, row in data["datasets"].items()}


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while block := file.read(CHUNK):
            digest.update(block)
    return digest.hexdigest()


def fetch(source: Source, target: Path, *, tries: int = 5, wait_s: float = 5) -> None:
    """Download to `target`, going on from a part that is already there."""
    part = target.with_suffix(".part")
    for attempt in range(1, tries + 1):
        try:
            _fetch_rest(source, part)
            part.replace(target)
            return
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            if attempt == tries:
                raise DownloadError(f"{source.key}: {exc}") from exc
            print(f"  {source.key}: connection lost ({exc}), trying again", flush=True)
            time.sleep(wait_s)


def _fetch_rest(source: Source, part: Path) -> None:
    have = part.stat().st_size if part.exists() else 0
    if source.size is not None and have == source.size:
        return
    headers = dict(HEADERS)
    if have:
        headers["Range"] = f"bytes={have}-"
    request = urllib.request.Request(source.url, headers=headers)
    with urllib.request.urlopen(request, timeout=60) as response:
        resumed = response.status == 206
        done = have if resumed else 0  # The server may ignore Range and send everything.
        length = response.headers.get("Content-Length")
        total = done + int(length) if length else None
        next_report = done
        with part.open("ab" if resumed else "wb") as file:
            while block := response.read(CHUNK):
                file.write(block)
                done += len(block)
                if done >= next_report:
                    of = f" of {total / 1e6:.0f}" if total else ""
                    print(f"  {source.key}: {done / 1e6:.0f}{of} MB", flush=True)
                    next_report = done + 100 * CHUNK
    if total is not None and done != total:
        raise ConnectionError(f"got {done} of {total} bytes")


def check(source: Source, archive: Path) -> None:
    """Make sure the zip is complete and is the version we know."""
    if source.sha256 is not None and sha256_of(archive) != source.sha256:
        raise DownloadError(f"{source.key}: wrong checksum. Delete {archive} and try again.")
    with zipfile.ZipFile(archive) as bundle:
        files = [info for info in bundle.infolist() if not info.is_dir()]
        if source.files is not None and len(files) != source.files:
            raise DownloadError(f"{source.key}: {len(files)} files, expected {source.files}")
        if source.sha256 is None and (bad := bundle.testzip()) is not None:
            raise DownloadError(f"{source.key}: {bad} is damaged")


def prepare(source: Source, raw: Path = RAW, *, keep_zip: bool = False) -> Path:
    """Download, check and unpack one dataset. Does nothing if that was done before."""
    folder = raw / source.key
    if (folder / DONE).exists():
        print(f"{source.key}: already there")
        return folder
    raw.mkdir(parents=True, exist_ok=True)
    archive = raw / f"{source.key}.zip"
    if not archive.exists():
        fetch(source, archive)
    check(source, archive)
    shutil.rmtree(folder, ignore_errors=True)  # A half-unpacked folder from an earlier try.
    with zipfile.ZipFile(archive) as bundle:
        bundle.extractall(folder)
    (folder / DONE).write_text(f"{source.doi}\n", encoding="utf-8")
    if not keep_zip:
        archive.unlink()
    print(f"{source.key}: ready in {folder}")
    return folder


def main() -> int:
    sources = load_sources()
    parser = argparse.ArgumentParser(description="Download the public plastic datasets.")
    parser.add_argument("keys", nargs="*", help=f"any of: {', '.join(sources)} (default: all)")
    parser.add_argument("--keep-zip", action="store_true", help="do not delete the zip files")
    args = parser.parse_args()
    if unknown := sorted(set(args.keys) - set(sources)):
        parser.error(f"unknown dataset: {', '.join(unknown)}")
    failed = 0
    for key in args.keys or sources:
        try:
            prepare(sources[key], keep_zip=args.keep_zip)
        except DownloadError as exc:
            print(f"FAILED {exc}", file=sys.stderr)
            failed += 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
