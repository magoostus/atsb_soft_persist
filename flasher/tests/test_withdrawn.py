# Copyright (c) 2026 Rieger Gergő and the ATSB contributors
"""An image that was withdrawn is refused wherever it comes from. With a placeholder that the program is told to be one."""
import json

import pytest

from atsb.core.errors import ManagerError
from atsb.core.fsutil import sha256_bytes
from atsb.operations.firmware import InstallFirmware
from atsb.packages import withdrawn
from atsb.updates.fetch import Cancel
from firmware_files import make
from simulated import SimulatedStagebox
from simulated_updates import manifest, refused, server  # noqa: F401 - one is a fixture

WORDS = "This image was withdrawn"


def withdraw(monkeypatch, payload: bytes) -> None:
    monkeypatch.setitem(withdrawn._FAULTY_MEMORY, sha256_bytes(payload), len(payload))


def test_the_four_with_the_faulty_memory_are_known(services):
    """What is sent of SoundGrid 1.6.0 and AoIP 0.3.2 for two of the older boxes: the hashes that their manifests named."""
    assert {h[:8] for h in withdrawn._FAULTY_MEMORY} == {"53f76e73", "1f604e8d", "fe083d92", "1fe9076b"}
    assert all(len(h) == 64 for h in withdrawn._FAULTY_MEMORY) and withdrawn.why_withdrawn(b"another image") == ""


@pytest.mark.parametrize("in_front", [0, 1])
def test_it_is_no_package_of_the_user(services, tmp_path, monkeypatch, in_front):
    """Also with something behind it, and in front."""
    payload = services.payload(make(services, tmp_path))
    withdraw(monkeypatch, payload[in_front:-10])
    with pytest.raises(ManagerError, match=WORDS):
        make(services, tmp_path, version="1.3.0")


def test_one_that_was_added_earlier_is_not_written(services, usb, tmp_path, monkeypatch):
    package = make(services, tmp_path)
    usb.devices[:] = [unit := SimulatedStagebox("SD16 03.00")]
    assert InstallFirmware(services, package).prepare().ready
    withdraw(monkeypatch, services.payload(package))
    package.file.with_suffix(".json").write_text(json.dumps(package.data | {"name": "Mine", "id": "mine"}), "utf-8")
    plan = InstallFirmware(services, services.registry.local_firmware()[0][0]).prepare()
    assert not plan.ready and WORDS in plan.error.what and not unit.reports


def test_an_update_list_does_not_bring_it_back(server, services, resources, monkeypatch):  # noqa: F811
    m, image = manifest(resources)
    withdraw(monkeypatch, services.backends[m["backend"]].payload(image))
    server.publish((m, image))
    services.updates.check(Cancel())
    assert WORDS in refused(lambda: services.updates.download_firmware(Cancel()), "PACKAGE_INVALID").what
    assert not services.updates.adopt()
