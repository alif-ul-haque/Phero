import hashlib
import http.server
import io
import threading
import zipfile
from collections.abc import Iterator
from pathlib import Path

import pytest

from phero_ml.download import DownloadError, Source, fetch, load_sources, prepare

buffer = io.BytesIO()
with zipfile.ZipFile(buffer, "w") as bundle:
    bundle.writestr("a/photo.jpg", b"x" * 5000)
    bundle.writestr("a/label.txt", b"0 0.5 0.5 0.1 0.1")
ZIP = buffer.getvalue()


class Server(http.server.BaseHTTPRequestHandler):
    cut_once = False
    ranges: list[str | None] = []

    def do_GET(self) -> None:
        wanted = self.headers.get("Range")
        Server.ranges.append(wanted)
        body = ZIP[int(wanted.removeprefix("bytes=").rstrip("-")) :] if wanted else ZIP
        self.send_response(206 if wanted else 200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if Server.cut_once:
            Server.cut_once = False
            body = body[:100]
        self.wfile.write(body)

    def log_message(self, *args: object) -> None:
        pass


@pytest.fixture
def url() -> Iterator[str]:
    Server.cut_once, Server.ranges = False, []
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/x.zip"
    server.shutdown()
    server.server_close()


def source(
    url: str, sha256: str | None = hashlib.sha256(ZIP).hexdigest(), files: int | None = None
) -> Source:
    return Source(
        key="x",
        title="X",
        page="",
        doi="10.1/x",
        licence="CC BY 4.0",
        url=url,
        size=len(ZIP),
        sha256=sha256,
        files=files,
    )


def test_every_dataset_may_be_used_and_is_checked() -> None:
    for entry in load_sources().values():
        assert entry.licence == "CC BY 4.0"
        assert entry.doi and entry.page.startswith("https://")
        assert entry.sha256 or entry.files


def test_dataset_is_unpacked_once(url: str, tmp_path: Path) -> None:
    folder = prepare(source(url), tmp_path)
    assert (folder / "a" / "photo.jpg").stat().st_size == 5000
    assert not (tmp_path / "x.zip").exists()
    prepare(source(url), tmp_path)
    assert len(Server.ranges) == 1


def test_download_goes_on_after_a_lost_connection(url: str, tmp_path: Path) -> None:
    Server.cut_once = True
    fetch(source(url), tmp_path / "x.zip", wait_s=0)
    assert (tmp_path / "x.zip").read_bytes() == ZIP
    assert Server.ranges == [None, "bytes=100-"]


def test_changed_file_is_not_unpacked(url: str, tmp_path: Path) -> None:
    with pytest.raises(DownloadError, match="wrong checksum"):
        prepare(source(url, sha256="0" * 64), tmp_path)
    assert not (tmp_path / "x").exists()


def test_missing_files_are_noticed(url: str, tmp_path: Path) -> None:
    with pytest.raises(DownloadError, match="2 files, expected 3"):
        prepare(source(url, sha256=None, files=3), tmp_path)
