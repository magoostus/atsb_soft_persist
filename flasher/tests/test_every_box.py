# Copyright (c) 2026 Rieger Gergő and the ATSB contributors
"""Every type of box that the program writes, in the order that its owner is told: original, ours, original. The blocks must be those that the official
updater sends (docs/original-updates.md). With the definitions of the repository, and SIMULATED hardware only.

The official files are not in the repository. Where they are on this computer (ATSB_OFFICIAL_UPDATES names their folder) the real ones are used, else the
way back is tried with placeholders of the same sizes."""
import json
import os
import random
import struct
from dataclasses import replace
from pathlib import Path

import pytest

from atsb.core.errors import ManagerError
from atsb.core.fsutil import sha256_bytes
from atsb.flashing.backends import BACKENDS, sdx_protocol as p
from atsb.operations.base import Job, Outcome
from atsb.operations.choices import for_revision, versions_for
from atsb.operations.firmware import InstallFirmware, RestoreFactory
from atsb.operations.package_maker import make_package
from atsb.operations.services import Services
from atsb.packages.local import LocalPackages
from atsb.packages.registry import Registry
from atsb.platform.paths import SOURCE, DataPaths
from window_driver import open_window  # noqa: F401 - first: chooses the Qt platform
from atsb.ui.firmware_panel import FirmwarePanel
from conftest import HEADER, placeholder_bit
from s32_box import OwnBoxes, bit
from simulated import SimulatedStagebox, SimulatedUsb, factory_updater

# (box, revision): what it says on USB, and the FPGA image and the controller of its official update in bytes, as the
# updater has them in its machine code. The S32 B has a file format of its own: test_s32.py.
OLD, NEW = "xilinx", "lattice"
BOXES = {
    ("behringer-sd8", "B"): (0x1397, 0x00F5, "SD8  03.00", NEW, 582690, 12288), ("behringer-sd16", "B"): (0x1397, 0x00F5, "SD16 03.00", NEW, 582690, 12288),
    ("behringer-s32", "A"): (0x1397, 0x00D6, "S32", OLD, 511752, 12288),
    ("behringer-s16", "A"): (0x1397, 0x00D2, "S16", OLD, 510008, 16384), ("behringer-s16", "B"): (0x1397, 0x00F6, "S16", NEW, 582690, 16384),
    ("midas-dl16", "A"): (0x26A0, 0x0005, "DL16", OLD, 510008, 16384), ("midas-dl16", "B"): (0x26A0, 0x000C, "DL16", NEW, 582690, 16384),
    ("midas-dl32", "A"): (0x26A0, 0x0006, "DL32", OLD, 511752, 12288), ("midas-dl32", "B"): (0x26A0, 0x000D, "DL32", NEW, 582691, 12288),
    ("midas-dl8", "B"): (0x26A0, 0xDF02, "DL8", NEW, 582690, 10240)}
FILES = {"behringer-sd8": "Behringer_SD8_SD16", "behringer-sd16": "Behringer_SD8_SD16", "behringer-s32": "Behringer_S32", "behringer-s16": "Behringer_S16",
         "midas-dl16": "Midas_DL16", "midas-dl32": "Midas_DL32", "midas-dl8": "Midas_DL8"}
every = pytest.mark.parametrize("which", BOXES, ids="-".join)
old = pytest.mark.parametrize("which", [w for w, b in BOXES.items() if b[3] == OLD], ids="-".join)
new = pytest.mark.parametrize("which", [w for w, b in BOXES.items() if b[3] == NEW], ids="-".join)
ALL = {"audio-safe", "keep-power", "unproven"}


class Unit(SimulatedStagebox):
    """One box of a type. A Lattice type has no second write: its own official image, 285 blocks in rising order, would not survive one."""

    def __init__(self, which, serial="UNIT1"):
        self.vid, self.pid, product, self.fpga, *_ = BOXES[which]
        super().__init__(product, self.pid, serial, self.vid)
        self.order = []

    def _program(self, number, data):
        self.order.append(number)
        if self.fpga == OLD or number < p.FPGA_PAGE_BASE:
            return super()._program(number, data)
        n = number - p.FPGA_PAGE_BASE
        assert 0 <= n < 512
        self.flash[n * p.PAGE:(n + 1) * p.PAGE] = data


@pytest.fixture
def usb():
    return SimulatedUsb()


@pytest.fixture
def services(tmp_path, usb):
    paths = DataPaths(tmp_path / "data").create()
    registry = Registry(SOURCE, LocalPackages(paths.local_firmware))
    ids = {b: frozenset((d.usb_vid, r.usb_pid) for d in registry.devices for r in d.revisions if r.backend == b.id) for b in BACKENDS}
    s = Services(paths, registry, [b(i, OwnBoxes(usb, i), sleep=lambda _: None) for b, i in ids.items()], tmp_path / "lock")
    s.accept_terms(s.terms.version)
    return s


def our_image(which, blocks=180) -> tuple[bytes, bytes]:
    """(file, what the FPGA must find) of a firmware of so many blocks."""
    noise = random.Random("-".join(which)).randbytes(blocks * p.PAGE)
    if BOXES[which][3] == NEW:
        data = bit(60) + b"\0ATSB %s revision B aoip unit 1\0" % which[0].encode() + noise
        return (whole := data[:blocks * p.PAGE - 4]), whole
    payload = (HEADER + noise)[:blocks * p.PAGE - 4]
    return placeholder_bit(b"")[:67] + struct.pack(">I", len(payload)) + payload, payload


def ours(services, tmp_path, which, blocks=180):
    data, sent = our_image(which, blocks)
    file = tmp_path / "ours.bit"
    file.write_bytes(data)
    return make_package(services, file, name="Ours", version="0.1", device=which[0], revision=which[1], purpose="Test"), sent


def official(services, tmp_path, which) -> Path:
    """The real update of the maker, or one of the same build whose hashes the program is told."""
    if (folder := os.environ.get("ATSB_OFFICIAL_UPDATES")) and (real := Path(folder) / f"{FILES[which[0]]}_Firmware_3_1.zip").exists():
        return real
    _, _, _, kind, size, controller = BOXES[which]
    fpga = bit(size, b"\x31\x07\x99") if kind == NEW else (HEADER + bytes(range(256)) * 2100)[:size]
    program = bytes(i * 7 & 0xFF for i in range(controller))
    update = services.registry.originals[update_id(services, which)]
    update.releases[0]["sha256"] = {"fpga": sha256_bytes(fpga), "controller": sha256_bytes(program)}
    file = tmp_path / "update.exe"
    file.write_bytes(factory_updater(fpga, program, update.payloads["fpga"]["symbol"].encode()))
    return file


def revision(services, which):
    return next(r for d in services.registry.devices if d.id == which[0] for r in d.revisions if r.id == which[1])


def update_id(services, which):
    return revision(services, which).original.update


def write(op, more=frozenset()):
    plan = op.prepare()
    assert plan.ready, plan.error
    assert {a.id for a in plan.acknowledgements} == ALL | more and "own risk" in " ".join(a.text for a in plan.acknowledgements)
    return op.run(Job(), ALL | more)


def test_the_table_is_complete(services):
    """A type that somebody calls supported has its line here, or tests of its own."""
    own = {("behringer-sd8", "A"), ("behringer-sd16", "A"), ("behringer-s32", "B")}
    assert {(d.id, r.id) for d in services.registry.devices for r in d.supported_revisions} == BOXES.keys() | own
    for which, (_, pid, _, _, fpga, controller) in BOXES.items():
        r = revision(services, which)
        sizes = services.registry.originals[r.original.update].payloads
        assert (r.usb_pid, sizes["fpga"]["size"], sizes["controller"]["size"]) == (pid, fpga, controller), which
        assert r.original.level == "simulated" and r.way_back_known == (which == ("midas-dl32", "A")), "only one owner has gone back, that of an old DL32"


@every
def test_original_ours_original(services, usb, tmp_path, which):
    usb.devices.append(unit := Unit(which))
    front = 0 if which[0] == "midas-dl8" else 4
    package, sent = ours(services, tmp_path, which)
    update = official(services, tmp_path, which)
    for step in ("original", "ours", "original"):
        unit.order.clear()
        unit.restarted = False
        op = InstallFirmware(services, package) if step == "ours" else RestoreFactory(services, update)
        assert write(op).outcome is Outcome.VERIFIED and not unit.restarted, "it starts only after USB is out"
        fpga = sent if step == "ours" else op.image.fpga
        assert bytes(unit.flash[front:front + len(fpga)]) == fpga and (not front or unit.flash[:4] == struct.pack(">I", len(fpga)))
        # An SD8 or SD16 tells the version of its controller: the one of the update is not written again.
        controller = range(4, 4 + BOXES[which][5] // p.PAGE) if step == "original" and not services.device().controller_version else ()
        assert unit.order == [*range(0x1000, 0x1000 + -(-(front + len(fpga)) // p.PAGE)), *controller], "the order of the official updater"
        if step == "original":
            assert len(fpga) == BOXES[which][4]
        if controller:
            assert b"".join(unit.controller[n] for n in controller) == op.image.controller


def test_two_types_can_have_the_same_version(services, usb, tmp_path):
    """Neither hides the other, and the page of one never takes its file for the changed file of the other."""
    for r, name in (("A", "a"), ("B", "b")):
        folder = tmp_path / name
        folder.mkdir()
        if r == "A":
            (file := folder / "ours.bit").write_bytes(placeholder_bit(b"\x5a\x77"))
            make_package(services, file, name="Ours", version="0.1", device="behringer-sd8", revision="A", purpose="Test")
        else:
            (file := folder / "ours.bit").write_bytes(our_image(("behringer-sd8", "B"))[0])
            make_package(services, file, name="Ours", version="0.1", device="behringer-sd8", revision="B", purpose="Test")
    definition = next(d for d in services.registry.devices if d.id == "behringer-sd8")
    all_ = versions_for(services, definition)
    ours_ = next(v for v in all_ if v[0].name == "Ours")
    assert sorted(c.package.revisions[0] for c in ours_) == ["A", "B"] and all(FirmwarePanel._now(c, all_) is c for c in ours_)
    assert [len(v) for v in for_revision(all_, None) if v[0].name == "Ours"] == [1]
    for r in definition.revisions:
        shown = next(v for v in for_revision(all_, r) if v[0].name == "Ours")
        assert [c.package.revisions for c in shown] == [(r.id,)] or [list(c.package.revisions) for c in shown] == [[r.id]]


@pytest.mark.parametrize("which", [("behringer-sd16", "B"), ("midas-dl32", "B"), ("behringer-s32", "A")], ids="-".join)
def test_the_page_stays_on_the_type_that_was_unplugged(services, usb, open_window, which):  # noqa: F811
    """Not on the first type of the model: the next try of a write that broke off would lose its file there."""
    gui = open_window(services)
    gui.connect(unit := Unit(which))
    definition = services.device().definition
    unit.connected = False
    gui.connect()
    assert gui.w.home._revision(definition, None).id == which[1]


@old
def test_a_large_image_of_an_old_type_goes_as_on_the_sd8(services, usb, tmp_path, which):
    """Above the 250 blocks of the original: no true length, which would erase the flash, and each block before the one that it damages. With a warning of its own."""
    usb.devices.append(unit := Unit(which))
    package, sent = ours(services, tmp_path, which, blocks=290)
    op = InstallFirmware(services, package)
    assert write(op, {"larger"}).outcome is Outcome.VERIFIED
    assert unit.loaded_image(len(sent)) == sent and int.from_bytes(unit.flash[:4], "big") == p.LENGTH_CAP
    assert unit.order == [n for n, _ in p.send_order(p.fpga_pages(sent))] != sorted(unit.order)
    with pytest.raises(ManagerError, match="291 pages"):
        ours(services, tmp_path, which, blocks=291)


@pytest.mark.parametrize("blocks, more", [(271, set()), (272, {"larger"})])
def test_the_size_that_a_dl32_came_back_from_asks_nothing_more(services, usb, tmp_path, blocks, more):
    """271 pages, those of SoundGrid 1.6.2. One more, as AoIP has, still says that nobody has gone back from it."""
    usb.devices.append(Unit(which := ("midas-dl32", "A")))
    plan = InstallFirmware(services, ours(services, tmp_path, which, blocks)[0]).prepare()
    assert {a.id for a in plan.acknowledgements} == ALL | more
    assert "Nobody has reported" not in " ".join(a.text for a in plan.acknowledgements)


@new
def test_a_new_type_takes_no_more_than_the_original_has(services, tmp_path, which):
    ours(services, tmp_path, which, blocks=285)
    with pytest.raises(ManagerError, match="286 pages"):
        ours(services, tmp_path, which, blocks=286)


@every
def test_nothing_goes_to_another_box(services, usb, tmp_path, which):
    package, _ = ours(services, tmp_path, which)
    for other in BOXES.keys() - {which}:
        usb.devices[:] = [unit := Unit(other)]
        assert not InstallFirmware(services, package).prepare().ready and not unit.reports, other


@new
def test_a_bitstream_that_names_another_box_is_refused(services, usb, tmp_path, which):
    """Whatever the package says: all new types have the same FPGA, and the pins of a DL8 are not those of an SD8."""
    usb.devices.append(unit := Unit(which))
    package, sent = ours(services, tmp_path, which)
    op = InstallFirmware(services, package)
    assert op.prepare().ready
    other = "midas-dl8" if which[0] != "midas-dl8" else "behringer-sd8"
    wrong = replace(op.image, fpga=sent.replace(which[0].encode(), other.encode()))
    with pytest.raises(ManagerError) as e:
        services.backend(services.device()).validate(services.device(), wrong)
    assert other in e.value.detail and not unit.reports


def cut_original(services, which) -> bytes:
    """The FPGA image as it lies in the official update of `which`, a placeholder that the program is told to know."""
    size = BOXES[which][4]
    fpga = bit(size, b"\x31\x07\x99") if BOXES[which][3] == NEW else (HEADER + bytes(range(256)) * 2100)[:size]
    services.registry.originals[update_id(services, which)].releases[0]["sha256"]["fpga"] = sha256_bytes(fpga)
    return fpga


def refused_everywhere(services, tmp_path, which, data) -> None:
    """As a package of the user, for every box with the same FPGA."""
    (file := tmp_path / "cut.bit").write_bytes(data)
    for box, r in (w for w, b in BOXES.items() if b[3] == BOXES[which][3]):
        with pytest.raises(ManagerError, match="original firmware of the manufacturer"):
            make_package(services, file, name="Cut", version="0.1", device=box, revision=r, purpose="Test")


@pytest.mark.parametrize("behind", [0, 1, 30])
@every
def test_an_original_is_no_package_of_the_user(services, tmp_path, which, behind):
    """Cut out of its update it could else be added for any box with the same FPGA. A few bytes behind it change its hash, and not what the FPGA reads."""
    refused_everywhere(services, tmp_path, which, cut_original(services, which) + b"\xff" * behind)


@pytest.mark.parametrize("in_front", [b"\xff", b"\xff" * 16, b"\0" * 300], ids=len)
@old
def test_nor_is_one_with_something_in_front(services, tmp_path, which, in_front):
    """The FPGA skips it up to the sync word, and nothing in a Xilinx image names a box. A Lattice one names its design: the test below."""
    refused_everywhere(services, tmp_path, which, in_front + cut_original(services, which) + b"\xff" * 8)


@pytest.mark.parametrize("behind", [0, 8])
@every
def test_an_original_with_a_manifest_written_by_hand_is_not_written(services, usb, tmp_path, which, behind):
    """Straight into the data folder, past everything that looks at a package that is added: the write itself looks once more."""
    package, _ = ours(services, tmp_path, which)
    data = cut_original(services, which) + b"\xff" * behind
    package.file.write_bytes(data)
    changed = package.data | {"size": len(data), "sha256": sha256_bytes(data), "payload_sha256": sha256_bytes(data)}
    package.file.with_suffix(".json").write_text(json.dumps(changed), "utf-8")
    usb.devices.append(unit := Unit(which))
    package, = services.registry.local_firmware()[0]
    plan = InstallFirmware(services, package).prepare()
    assert not plan.ready and "original firmware of the manufacturer" in plan.error.what and not unit.reports


@pytest.mark.parametrize("in_front", [0, 0x60, 0x200])
@pytest.mark.parametrize("design, boxes", [("SD8", {"behringer-sd8", "behringer-sd16"}), ("S16", {"behringer-s16", "midas-dl16"}), ("DL32", {"midas-dl32"}), ("DL8", {"midas-dl8"})])
def test_a_piece_of_an_original_goes_to_no_other_box(services, tmp_path, design, boxes, in_front):
    """Its hash is that of no known file. The bitstreams of the maker name their design in the head, at this place; the FPGA skips what stands before it."""
    (file := tmp_path / "piece.bit").write_bytes(b"\xff" * in_front + (b"\xff\0" + b" " * 162 + f"{design}_impl1.ncd\0".encode() + bit(9000))[:8000])
    taken = set()
    for box, r in (w for w, b in BOXES.items() if b[3] == NEW):
        try:
            make_package(services, file, name=f"Piece {box}", version="0.1", device=box, revision=r, purpose="Test")
        except ManagerError as e:
            assert "original one for" in e.detail or "is known for" in e.what
        else:
            taken.add(box)
            for p in services.paths.local_firmware.iterdir():           # else the next box is refused for this one
                p.unlink()
    assert taken == boxes


@every
def test_the_original_of_another_box_is_refused(services, usb, tmp_path, which):
    usb.devices.append(unit := Unit(which))
    for other in {w[0]: w for w in BOXES if FILES[w[0]] != FILES[which[0]]}.values():
        plan = RestoreFactory(services, official(services, tmp_path, other)).prepare()
        assert not plan.ready and not unit.reports, other
