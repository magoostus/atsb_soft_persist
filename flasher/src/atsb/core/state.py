"""What this program did, per stagebox.

The installed firmware version cannot be read over USB, so the record kept here is the only
history available, and it is always presented as such.

A unit without a serial number is known only while it stays plugged in: its record is kept in memory and never written to the disk,
where the next unit of its kind would find it.

A file that cannot be read at this moment: what is only shown counts as not known, but nothing is written over it (OSError).
"""
from __future__ import annotations

import logging
import threading
from datetime import datetime
from pathlib import Path

from .fsutil import read_json, write_json

log = logging.getLogger(__name__)
NO_SERIAL = "no-serial:"            # start of the key of such a unit
FIELDS = ("model", "firmware", "version", "status", "date", "detail")


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _is_record(r) -> bool:
    """Every field that is there is text; the version is None for an original firmware. Asked here, where the file is read, so that no reader has to."""
    return isinstance(r, dict) and all(isinstance(r[f], str) or (f == "version" and r[f] is None) for f in FIELDS if f in r)


def _are_records(data: dict) -> bool:
    return all(_is_record(r) for r in data.values())


def _to_show(read) -> dict:
    """What `read` finds, or nothing if the file cannot be read now."""
    try:
        return read()
    except OSError as e:
        log.warning("not read: %r", e)
        return {}


class State:
    def __init__(self, folder: Path):
        self._devices = folder / "devices.json"
        self._config = folder.parent / "config/settings.json"
        self._guard = threading.Lock()
        self._unnamed: dict[str, dict] = {}         # records of units without a serial number

    # status: writing -> written -> confirmed | startup_failed ; or interrupted
    def device(self, key: str, model: str | None = None) -> dict | None:
        """Record of one unit. With `model`, only if it is of that model: two makers may use the same serial number."""
        record = _to_show(lambda: self._records(key)).get(key)
        return record if record and record.get("model", model) == (model or record.get("model")) else None

    def only_device(self, model: str) -> dict | None:
        """Record of the only stagebox of this model ever written here. None if there are several: which of them is meant
        is not known before one is connected."""
        found = [r for r in _to_show(self._stored).values() if r.get("model") == model]
        return found[0] if len(found) == 1 else None

    def set_device(self, key: str, **values) -> None:
        all_ = self._records(key)
        self._keep(key, {**all_, key: {**all_.get(key, {}), **values, "date": _now()}})

    def restore_device(self, key: str, record: dict | None) -> None:
        """Put back an earlier record: nothing was written after all."""
        others = {k: r for k, r in self._records(key).items() if k != key}
        self._keep(key, others | ({key: record} if record else {}))

    def _records(self, key: str) -> dict[str, dict]:
        """All records of the kind that `key` belongs to."""
        return self._unnamed if key.startswith(NO_SERIAL) else self._stored()

    def _stored(self) -> dict[str, dict]:
        return read_json(self._devices, _are_records)

    def _keep(self, key: str, records: dict[str, dict]) -> None:
        if key.startswith(NO_SERIAL):
            self._unnamed = records
        else:
            write_json(self._devices, records)

    def setting(self, name: str, default=None):
        return _to_show(lambda: read_json(self._config)).get(name, default)

    def set_setting(self, name: str, value) -> None:
        with self._guard:                   # the live side keeps addresses from its own thread
            all_ = read_json(self._config)
            all_[name] = value
            write_json(self._config, all_)

    def remember(self, name: str, value) -> None:
        """Like `set_setting`, for an answer or a habit of the user: if it cannot be kept, the program goes on and asks again next time."""
        try:
            self.set_setting(name, value)
        except OSError as e:
            log.warning("%s not kept: %r", name, e)
