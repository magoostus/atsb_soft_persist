"""Small file helpers shared by the packages, the local record and the build scripts."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import tempfile
from pathlib import Path

log = logging.getLogger(__name__)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(1 << 20):
            h.update(block)
    return h.hexdigest()


def tree_hashes(root: Path) -> dict[str, str]:
    """{relative posix path: sha256} of every file below root."""
    return {p.relative_to(root).as_posix(): sha256_file(p) for p in sorted(root.rglob("*")) if p.is_file()}


def write_bytes(path: Path, data: bytes) -> None:
    """Atomic replacement: a crash never leaves a half-written file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def write_json(path: Path, data) -> None:
    write_bytes(path, json.dumps(data, indent=2, ensure_ascii=False).encode("utf-8"))


def read_json(path: Path, valid=lambda data: True) -> dict:
    """The object in a state file, empty if there is no file. `valid`: says whether the object has the shape of this file.

    A damaged file must not block the technician: it is kept aside, and the start is clean. A file that only cannot be read now is not
    damaged. It stays, and OSError goes to the caller, who must not write a new one over it."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not valid(data):
            raise ValueError("another shape")
        return data
    except FileNotFoundError:
        return {}
    except ValueError as e:
        log.warning("%s is damaged and kept aside: %s", path.name, e)
        try:
            path.replace(path.with_suffix(path.suffix + ".damaged"))
        except OSError:
            pass
        return {}


def safe_relative(name: str) -> bool:
    """True for a plain relative path that stays inside its folder."""
    p = name.replace("\\", "/")
    return bool(p) and not p.startswith("/") and ":" not in p and ".." not in p.split("/")
