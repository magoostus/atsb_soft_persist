# Versions and releases

Every firmware has its own version and changelog, and so has ATSB Flasher. There is no version of the whole repository;
its [changelog](../CHANGELOG.md) lists what concerns no single part, and links the others.

| What | Version in | Changelog | Tag |
|---|---|---|---|
| a firmware | its manifest, or the top heading of its changelog while there is none | `boxes/<box>/<firmware>/CHANGELOG.md` | `<box>-<firmware>-<version>`, for example `behringer-sd16-soundgrid-1.3.0` |
| ATSB Flasher | `flasher/src/atsb/__init__.py` | [flasher/CHANGELOG.md](../flasher/CHANGELOG.md) | `flasher-<version>` |
| ATSB VSC | `mac-aoip/driver/Info.plist` | the table of tests in [its README](../mac-aoip/README.md) | none: it is inside ATSB Flasher |

Versions are `MAJOR.MINOR.PATCH`.

## A firmware

1. Build, then test on hardware with an approved plan, for the SD16 its [checklist](../boxes/behringer-sd16/soundgrid/docs/hardware-checklist.md).
2. Write the manifest of the exact file that was tested, with its [level](../boxes/README.md), and update the validation document, the
   changelog and the table of the boxes. `flasher/tests/test_boxes.py` compares them.
3. ISE writes the build time into the header of a `.bit` file, so a rebuilt file never has the same SHA-256.
4. An image that is given to others needs both Required Notice lines, the PolyForm Noncommercial licence and, for the
   SoundGrid firmware, the MIT text of WavesProtocol beside it. It never goes into Git.

## ATSB Flasher

1. Raise `__version__`, complete the changelog with the day of the release, run `make test`. Set `MIN_SERIAL` in `updates/config.py` to the serial of the update list that comes out with this release (step 5).
2. **Build from the public commit.** First bring the finished work into the public repository, then build in a clean checkout of that commit: `release-manifest.json` names the commit it was built from, and that one has to
   exist there. In a checkout of another commit with the same files, set `ATSB_COMMIT` to the public one.
   Build with the firmware images, on macOS with

   ```sh
   make flasher PYTHON=<python3.12 of uv or python.org> IMAGES=<folder> MAC_PACKAGE=<ATSB-VSC.pkg>
   ```

   on Windows with `scripts/build.ps1`: [how](../flasher/README.md#build).
   - **Name the Python.** Without `PYTHON` the build takes `python3`, on a Mac often that of Homebrew, made for the macOS of the build Mac only. The build refuses a Python made for a newer macOS than the 14.4 that the program promises.
     Releases so far have Python 3.12 of `uv`.
   - `MAC_PACKAGE` is the installer of [ATSB VSC](../mac-aoip/README.md), built from the same commit. Without it the build ends well too, and the Install button on the page This Mac stays off: `atsb_vsc_inside` in `release-manifest.json` names the version inside, or `null`.
   - Every image that a manifest pins must be there, and nothing else is taken. `release-manifest.json` lists what is inside.
     `scripts/verify_release.py` starts the finished program alone, looks for the licence and for manufacturer content, and writes `SHA256SUMS`.
   - 0.11.0 was signed and notarized. From 0.12.0 on the Mac version has no signature of an Apple developer: the notes of the release say so and link [the steps](../flasher/docs/user-guide.md#first-start-on-a-mac).
3. **The Intel version**, on the same Mac with Rosetta. It is a file of its own, and without it an Intel Mac hears of no new version.
   1. `uv python install cpython-3.12-macos-x86_64-none`, once.
   2. A second clean checkout of the same commit, because the build keeps its packages in the folder. The same command, with that Python as `PYTHON` and the same `IMAGES` and `MAC_PACKAGE`.
   3. The build names its two files itself: `ATSB-Flasher-macos-intel.zip` and `release-manifest-intel.json`.
   4. Each build writes a `SHA256SUMS` of its own two files. Put all four into one folder and make one for all of them there: `shasum -a 256 ATSB-Flasher-macos.zip release-manifest.json ATSB-Flasher-macos-intel.zip release-manifest-intel.json > SHA256SUMS`.
4. Packed Qt is under the LGPL: keep it unmodified, with its licence texts. Whether the noncommercial licence of the program
   fits all conditions of the LGPL is an open question; a release of the sources alone avoids it.
5. **The release and the update list are one step**, in one sitting. Until the new list is up, the new program refuses the old one, which offers firmware that this release replaced, and the programs that are out hear of nothing. So have the
   [list](updates.md#make-the-folder) made and signed, with both Mac programs in it, before the release is published. Then, at once:
   1. the tag `flasher-<version>` on the public commit, and the release with the files of steps 2 and 3;
   2. the list, into the release `updates`: [how](updates.md#publish-it-on-github);
   3. with the released program `ATSB-Flasher updates`: it has to report nothing to take.

**One new commit on top of the public one, never a merge or a push of another history**, and no tag made elsewhere. Read the difference to the public commit file by file before: a line that is taken away needs a reason, because the public
documents may hold edits of their own. Then, **in the checkout of the public repository** with the new commit on it, `python3 scripts/check_publication.py --history`: it reads every version of every file, so it says nothing useful in a
repository with other branches. It does not read the messages of the commits: read those yourself.

Publishing is a separate, manual decision of the owner of the repository.
