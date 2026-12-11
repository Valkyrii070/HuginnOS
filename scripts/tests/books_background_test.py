"""Books answers Qt events while reading the shelf and ignores an obsolete scan."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import threading
import time
from unittest.mock import patch
import zipfile

from PySide6.QtCore import QCoreApplication, QTimer, QUrl
from shiboken6 import delete

if os.geteuid() == 0:
    sys.exit("not as root")

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / "apps"))
app = QCoreApplication([])
gui = threading.get_ident()


def spin(done):
    until = time.monotonic() + 5
    while not done() and time.monotonic() < until:
        app.processEvents()
        time.sleep(0.005)
    assert done()


with TemporaryDirectory() as home, patch.dict(os.environ, {
    "HOME": home, "XDG_DATA_HOME": home, "XDG_CACHE_HOME": home, "XDG_CONFIG_HOME": home,
}):
    import huginn_extra as hx

    folder = Path(home) / "Books"
    folder.mkdir()
    old, new = folder / "old.epub", folder / "new.epub"
    old.touch()
    started, release = threading.Event(), threading.Event()
    calls = []

    def read(path):
        calls.append((path, threading.get_ident()))
        started.set()
        if threading.get_ident() != gui:
            assert release.wait(5)
        return {"title": path.stem, "author": "", "cover": "cover.png", "chapters": [{}]}

    with patch.object(hx, "read_epub", read):
        books = hx.Books()
        try:
            assert getattr(books, "loading", False) and not books.books, "startup read EPUBs before returning"
            tick = []
            QTimer.singleShot(0, lambda: tick.append(threading.get_ident()))
            spin(lambda: started.is_set() and tick)
            assert tick == [gui]
            assert len(calls) == 1 and calls[0][0] == old and calls[0][1] != gui
            published = []
            books.changed.connect(lambda: published.extend(row["title"] for row in books.books))
            old.unlink()
            with zipfile.ZipFile(new, "w") as book:
                book.writestr("cover.png", b"sample cover bytes")
        finally:
            release.set()
        spin(lambda: not books.loading and [row["title"] for row in books.books] == ["new"])
        assert "old" not in published
        cover = Path(QUrl(books.books[0]["cover"]).toLocalFile())
        assert cover.read_bytes() == b"sample cover bytes"

        started.clear()
        release.clear()
        books.rescan()
        try:
            spin(started.is_set)
            delete(books)
        finally:
            release.set()
        spin(lambda: not any(t.name == "books-scan" for t in threading.enumerate()))

print("Books background scan: startup, library changes, and teardown passed")
