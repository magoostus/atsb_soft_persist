# Copyright (c) 2026 Rieger Gergő and the ATSB contributors
"""One box whose revisions are programmed in different ways, as the two types of an S32. The definition is changed for these tests; the program itself refuses the old type.
SIMULATED hardware only."""
import json

import pytest

from window_driver import open_window  # noqa: F401 - first: chooses the Qt platform

from atsb.core.errors import ManagerError
from atsb.core.fsutil import sha256_bytes, write_json
from atsb.devices.base import RawDevice, identify
from atsb.operations.firmware import InstallFirmware, RestoreFactory
from atsb.operations.package_maker import make_package
from atsb.packages.registry import Registry
from conftest import placeholder_bit, write_index
from s32_box import ORIGINAL_BIT, UPDATE, SimulatedS32, official, package, s32_root, s32_services, s32_unit, s32_usb, single_parts  # noqa: F401

SDX, S32 = "sdx-usb-hid", "s32-usb-hid"


@pytest.fixture(autouse=True)
def old_type(s32_root):  # noqa: F811
    """The old type supported, with the protocol of the SD8 and SD16. Before anything reads the definitions."""
    path = s32_root / "boxes/behringer-s32/box.json"
    box = json.loads(path.read_text("utf-8"))
    old = next(r for r in box["revisions"] if r["id"] == "A")
    old.update(supported=True, backend=SDX, max_pages=250)
    old["original"] = {"update": "old-type", "level": "simulated", "validation": "Invented."}
    known = json.loads((s32_root / f"boxes/originals/{UPDATE}.json").read_text("utf-8"))      # the same file, another part of it
    known["payloads"]["fpga"]["size"] = 5000
    known["releases"][0]["sha256"]["fpga"] = sha256_bytes(ORIGINAL_BIT[:5000])
    write_json(s32_root / "boxes/originals/old-type.json", known)
    write_json(path, box)
    write_index(s32_root)


def test_each_revision_has_its_own(s32_services):  # noqa: F811
    s = s32_services
    assert (0x1397, 0x00D6) in s.usb_ids(SDX) and (0x1397, 0x00D6) not in s.usb_ids(S32) and (0x1397, 0x00F7) in s.usb_ids(S32)
    box = next(d for d in s.registry.devices if d.id == "behringer-s32")
    assert (box.backend_of(["A"]), box.backend_of(["B"]), box.backend_of(["A", "B"]), box.backend_of([])) == (SDX, S32, None, None)
    for pid, backend in ((0x00D6, SDX), (0x00F7, S32)):
        assert s.backend(identify(RawDevice(b"x", 0x1397, pid, "S32", "1"), s.registry.devices)).id == backend


def test_an_image_of_one_type_is_refused_for_the_other(s32_services, tmp_path):  # noqa: F811
    bit = tmp_path / "old.bit"
    bit.write_bytes(placeholder_bit(b"\x5a\xa5"))
    with pytest.raises(ManagerError):
        make_package(s32_services, bit, name="Old", version="0.1", device="behringer-s32", revision="B", purpose="Test")
    p = make_package(s32_services, bit, name="Old", version="0.1", device="behringer-s32", revision="A", purpose="Test")
    assert p.targets == {("behringer-s32", "A")}


def test_a_manifest_must_name_the_protocol_of_its_revisions(s32_root):  # noqa: F811
    folder = s32_root / "boxes/behringer-s32/test"
    data = placeholder_bit(b"\x5a\xa5")
    d = {"kind": "firmware", "id": "x", "name": "X", "purpose": "X", "version": "1.0", "device": "behringer-s32", "revisions": ["A"], "format": "xilinx-bit", "backend": SDX,
         "path": "x.bit", "size": len(data), "sha256": sha256_bytes(data), "payload_sha256": sha256_bytes(data), "minimum_manager_version": "0.13.0"}
    known = next(s32_root.glob("boxes/behringer-sd8/*/*.json"))
    base = json.loads(known.read_text("utf-8")) | d
    base.pop("controller_versions", None)
    for change, good in (({}, True), ({"backend": S32}, False), ({"revisions": ["B"]}, False), ({"revisions": ["A", "B"]}, False)):
        write_json(folder / "1.0.json", base | change)
        write_index(s32_root)
        if good:
            assert any(p.id == "x" for p in Registry(s32_root).firmware)
        else:
            with pytest.raises(ManagerError, match="another backend"):
                Registry(s32_root)


def test_the_right_one_is_opened_for_a_write(s32_services, s32_usb, s32_unit, tmp_path):  # noqa: F811
    p = package(s32_services, tmp_path, single_parts())
    assert InstallFirmware(s32_services, p).prepare().ready and s32_services.backend(s32_services.device()).id == S32


def test_one_official_file_serves_both_types(tmp_path):
    """The updater of the S32 holds an image for each. Whoever selects it once has the way back for both."""
    from atsb.flashing.factory import OfficialUpdate
    from atsb.flashing.factory_store import OriginalFiles
    data = {"one": b"first", "two": b"second"}
    file = tmp_path / "update.exe"
    file.write_bytes(b"firstsecond")

    class Part(OfficialUpdate):
        def cut(self, whole):
            return {"fpga": whole[:5] if self.id == "one" else whole[5:]}
    known = {id: Part(id, id, "", "", "", (), {"fpga": {}}, ({"version": "1", "sha256": {"fpga": sha256_bytes(d)}},), frozenset()) for id, d in data.items()}
    files = OriginalFiles(tmp_path / "copies", known)
    files.add(file, "two")
    assert {id: files.load(id).image.fpga for id in known} == data


@pytest.mark.parametrize("pid, update", [(0x00D6, "old-type"), (0x00F7, UPDATE)])
def test_the_way_back_takes_the_image_of_the_connected_type(s32_services, s32_usb, official, pid, update):  # noqa: F811
    s32_usb.devices[:] = [SimulatedS32(pid=pid)]
    op = RestoreFactory(s32_services, official)
    op.prepare()
    assert op.firmware.update.id == update


@pytest.mark.parametrize("update", ["old-type", UPDATE])
def test_two_originals_with_one_name_are_told_apart(s32_services, official, update):  # noqa: F811
    """The window asks before each write whether the chosen firmware is still the same. Found by a review: the original of the other type counted as a changed file."""
    from atsb.operations.choices import versions_for
    from atsb.ui.firmware_panel import FirmwarePanel
    s32_services.original.add(official)
    box = next(d for d in s32_services.registry.devices if d.id == "behringer-s32")
    firmwares = versions_for(s32_services, box)
    chosen = next(c for v in firmwares for c in v if c.update and c.update.id == update)
    assert chosen.ready and FirmwarePanel._now(chosen, firmwares) is chosen
