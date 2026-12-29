# Copyright (c) 2026 Rieger Gergő and the ATSB contributors
"""The command `install-firmware --yes` as a process of its own, on a SIMULATED stagebox: for what only a real end of a process shows.

Arguments: the resources, and a folder. In the middle of the write it waits until the file `go on` is there."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from atsb import cli  # noqa: E402
from atsb.flashing.backends import sdx_hid  # noqa: E402
from atsb.operations.services import Services  # noqa: E402
from atsb.packages.registry import Registry  # noqa: E402
from simulated import SimulatedStagebox, SimulatedUsb  # noqa: E402

MIDDLE = 60 * 36                # reports: after the line of block 25, long before the last one
PATIENCE = 60.0                 # seconds, so that no process stays behind a test that broke off


def main(resources: Path, folder: Path) -> int:
    unit = SimulatedStagebox()
    real = unit.write

    def write(data):
        end = time.monotonic() + PATIENCE
        while len(unit.reports) == MIDDLE and not (folder / "go on").exists() and time.monotonic() < end:
            time.sleep(0.01)
        return real(data)
    unit.write = write
    backend = sdx_hid.SdxHidBackend(frozenset(), SimulatedUsb(unit), sleep=lambda s: None)

    def services(paths):
        s = Services(paths, Registry(resources), [backend], folder / "lock")
        s.accept_terms(s.terms.version)
        return s
    cli.Services = services
    return cli.main(["--data-dir", str(folder / "data"), "install-firmware", "--yes"])


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
