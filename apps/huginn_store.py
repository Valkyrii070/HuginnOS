"""What the everyday apps share for keeping their own state (calendar.json, money.json and the like) on disk.

Two rules, each learned the hard way:
  - A file is written whole or not at all, and the app hears when it wasn't: through a temporary file of its own
    beside it, flushed to the disk before it takes the name, the folder flushed after (each app did some of this,
    and some swallowed the error and carried on as if saved).
  - A file that's there but can't be read is never taken for an empty one: it was read as "nothing yet", and the
    next save made the loss permanent. It's moved aside (name.damaged-<time>), and the app says so.
"""
import json
import os
import tempfile
import time
from pathlib import Path


class Damaged(Exception):
    """The file was there but couldn't be read; `kept` is where it was moved to (or "" if it couldn't be)."""

    def __init__(self, path: Path, kept: str):
        super().__init__(f"{path.name} couldn't be read" + (f"; it was kept as {Path(kept).name}" if kept else ""))
        self.kept = kept


def read_json(path, default=None, kind=dict):
    """The file's contents (`default` when there is no file yet). Raises Damaged when it's there but unreadable, or not
    a `kind`: it's moved aside first, so the next save can't write over the only copy."""
    path = Path(path)
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return default
    except OSError:
        raise                                                      # (unreadable for now: nothing is moved)
    try:
        data = json.loads(raw.decode("utf-8"))
        if kind is not None and not isinstance(data, kind):
            raise ValueError("not what this app keeps")
        return data
    except (ValueError, UnicodeDecodeError):
        kept = path.with_name(f"{path.name}.damaged-{time.strftime('%Y%m%d-%H%M%S')}")
        try:
            os.replace(path, kept)
        except OSError:
            kept = ""
        raise Damaged(path, str(kept)) from None


def write_json(path, data, mode: int = 0o600, indent=None) -> None:
    """Whole or not at all; raises OSError (the caller says so) when it couldn't be written."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.", suffix=".saving")
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=indent, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    try:
        d = os.open(str(path.parent), os.O_RDONLY)
        try:
            os.fsync(d)
        finally:
            os.close(d)
    except OSError:
        pass
