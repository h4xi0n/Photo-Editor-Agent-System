"""Cross-platform atomic file write utilities using temp file + os.replace."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any


def atomic_write_bytes(target: Path | str, data: bytes) -> Path:
    """Atomically write bytes to *target* via a same-directory temp file and os.replace."""
    dest = Path(target)
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{dest.name}.", suffix=".tmp", dir=str(dest.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, dest)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise
    return dest


def atomic_write_text(target: Path | str, text: str, encoding: str = "utf-8") -> Path:
    """Atomically write UTF-8 text to *target*."""
    return atomic_write_bytes(target, text.encode(encoding))


def atomic_write_json(target: Path | str, payload: Any, indent: int = 2) -> Path:
    """Atomically serialize *payload* as JSON to *target*."""
    serialized = json.dumps(payload, indent=indent, sort_keys=False) + "\n"
    return atomic_write_text(target, serialized)
