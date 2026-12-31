#!/usr/bin/env python3
# Copyright (c) 2026 ATSB contributors
"""Build a local Flasher package for the checked DL32 B image. No devices are opened."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
BOARD = ROOT / "boxes/shared/lattice/build/dl32-b-aoip"
sys.path.insert(0, str(ROOT / "flasher/src"))
from atsb.operations.package_maker import recognise
from atsb.operations.services import Services
from atsb.packages.manifest import validate_manifest
from atsb.platform.paths import DataPaths


def manifest(data):
    if data != (BOARD / "top.bit").read_bytes() or "ATSB midas-dl32 revision B aoip unit 1" not in (BOARD / "checked.txt").read_text():
        raise ValueError("Run make image BOX=dl32 KIND=aoip for unit 1 first")
    program = (BOARD / "fw/fw.bin").read_bytes()
    if (any(key not in program for key in (b"11dual", b"85ptpc", b"45rxmon", b"12v\0", b"2rx_fpp", b"45reject", b"55failure", b"84min_us"))
            or any(key in program for key in (b"15req_ms", b"H5adc13", b"dual/"))
            or "-DBOX_LIFE_ON_BOTH" not in (BOARD / "fw/built_with.txt").read_text().split()):
        raise ValueError("Expected the 0.3.5.17 PLL8 program")
    stamp = dict(re.findall(r'^#define FW_(DATE|COMMIT) +"([^"]+)"', (BOARD / "fw/build.h").read_text(), re.M))
    base = json.loads((ROOT / "boxes/midas-dl32/aoip/0.3.5-b.json").read_text())
    digest = hashlib.sha256(data).hexdigest()
    if digest == base["sha256"]:
        raise ValueError("Unexpected upstream image")
    name = "midas-dl32-b-aoip-pll8-0.3.5.17-" + digest[:12]
    return {
        "kind": "firmware", "id": name, "name": "DL32 PLL8", "short": "PLL8", "version": "0.3.5.17",
        "device": "midas-dl32", "revisions": ["B"], "format": "lattice-bit", "backend": "lattice-usb-hid",
        "size": len(data), "path": name + ".bit", "sha256": digest, "payload_sha256": digest,
        "minimum_manager_version": "0.14.2", "level": "simulated",
        "build": {"name": "DL32-B-PLL8", "commit": stamp["COMMIT"], "date": stamp["DATE"]},
        "authors": base["authors"] + ["S32 AoIP port contributors"], "licence": base["licence"],
        "source": "Local build of https://github.com/magoostus/atsb_soft_persist using the S32Flex+ AoIP PLL helper.",
        "redistribution": base["redistribution"] + " Include the S32 AoIP license and copyright notice.",
        "validation": "Experimental local rebuild. Hardware unverified. See the accompanying validation notes.",
        "purpose": "DL32 B PLL8, guarded ADC startup, redundant A+B, RX packet size and delay, TX minimum and PTP and flow diagnostics.",
        "note": "Bench use only. Follow the hardware test plan. One bridge per network.",
        "facts": {
            "Sample rate": "44.1 / 48 kHz",
            "PLL": "CS2000 CP, exact 64 Fs x 8",
            "Mic gain": "-2.5 to +45 dB in 2.5 dB steps",
            "Outputs": "Unity, nominal +21 dBu",
            "Boot": "Bridge v2 first, P1 248, 4 x 8 multicast",
            "Unicast": "4/8/16 FPP, up to 48 total slots"
        },
        "limitations": [
            "For Midas DL32 rev B Lattice only. FPGA only. Boots as a bridge. Only one bridge per LAN pair. No AES67 audio.",
            "Prepare the official Midas DL32 3.1 recovery file first. Recovery on this revision remains unverified.",
            "Before writing, switch off speakers and phantom power. Disconnect all XLRs and headphones. No live use.",
            "Outputs previously set to +18 dBu will be 6.02 dB louder at unity. Check levels before reconnecting.",
            "All 32 inputs multicast automatically at startup, even without listeners. Other session settings reset at power off.",
            "Use an isolated test network. A network client can turn on 48 V. Verify it is off at every input before reconnecting sources.",
            "USB out after a completed write. Cold boot at 48 kHz. Stop if the measured converter rate is wrong or unstable.",
            "ADC reset waits for 20 ms of qualified PLL speed on first release. MCU setup timing and converter operation require bench tests.",
            "Assumes CS2000-CP compatibility. PLL presence, clock lock, analog levels and channel order are unverified.",
            "Experimental 0.25 / 0.5 ms unicast may fail on 100 Mb/s. Default and multicast floor 1 ms. Limit 80 Mb/s audio TX.",
            "Unit 1 only. Other DL32 B AoIP units with that address must stay off this network. No 96 kHz mode."
        ],
    }


def main():
    data = (BOARD / "midas-dl32-b-aoip.bit").read_bytes()
    meta = manifest(data)
    validate_manifest(meta)
    out = ROOT / "build/dl32" / meta["sha256"][:12]
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        folder = Path(tmp) / "package"
        folder.mkdir()
        bit = folder / meta["path"]
        bit.write_bytes(data)
        info = bit.with_suffix(".json")
        info.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        services = Services(DataPaths(Path(tmp) / "test-import").create())
        pkg = recognise(services, info)
        if not pkg or not pkg.local or pkg.targets != {("midas-dl32", "B")} or services.payload(pkg) != data:
            raise ValueError("Local Flasher import did not reproduce the checked DL32 B payload")
        licenses = folder / "Licenses"
        licenses.mkdir()
        for path in ("LICENSE", "LICENSES/Apache-2.0.txt", "LICENSES/Inferno-FPGA-NOTICE.txt", "THIRD_PARTY_NOTICES.md", "DISCLAIMER.md"):
            shutil.copy(ROOT / path, licenses)
        shutil.copy(ROOT / "boxes/behringer-s32/s32flex-plus/aoip/LICENSE.txt", licenses / "S32-AoIP-LICENSE.txt")
        shutil.copy(ROOT / "boxes/midas-dl32/aoip/PLL8-TEST.md", folder)
        if out.exists():
            if not all((out / p.relative_to(folder)).read_bytes() == p.read_bytes() for p in folder.rglob("*") if p.is_file()):
                raise FileExistsError(f"Existing package differs in {out}")
        else:
            folder.rename(out)
    print("SHA-256", meta["sha256"])
    print("Verified Flasher import", out / info.name)


if __name__ == "__main__":
    main()
