#!/bin/bash
# Builds dist/ATSB-Flasher.app and its .zip from the staged resources (scripts/prepare_resources.py), for the architecture of the Python:
# ATSB-Flasher-macos.zip for Apple silicon, ATSB-Flasher-macos-intel.zip for Intel.
#   PYTHON=<python from python.org or uv> scripts/build_macos.sh
# For a release, both from the keychain of the build Mac:
#   ATSB_SIGN_IDENTITY="Developer ID Application: ..."   signs with the hardened runtime
#   ATSB_NOTARY_PROFILE=<notarytool profile>             has Apple notarize it and staples the ticket
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -n "${ATSB_NOTARY_PROFILE:-}" ] && [ -z "${ATSB_SIGN_IDENTITY:-}" ]; then
  echo "ERROR: ATSB_NOTARY_PROFILE needs ATSB_SIGN_IDENTITY" >&2; exit 1
fi
py=.venv-build/bin/python
[ -x $py ] || py="${PYTHON:-python3}"
"$py" scripts/check_build_python.py             # before it makes anything
rm -rf build dist
export ATSB_RESOURCES="${ATSB_RESOURCES:-$PWD/../build/staging/flasher/resources}"
[ -x .venv-build/bin/python ] || "$py" -m venv .venv-build
py=.venv-build/bin/python
$py -m pip install --disable-pip-version-check -q -r scripts/requirements-build.txt
$py scripts/prepare_resources.py --check
$py -m pytest -q --numprocesses auto           # half a minute; in one row the build of 0.11.0 took 35
$py -m PyInstaller --noconfirm --log-level WARN ATSB-Flasher.spec
rm -rf dist/ATSB-Flasher
zip=ATSB-Flasher-macos.zip
[ "$($py -c 'import platform; print(platform.machine())')" != x86_64 ] || zip=ATSB-Flasher-macos-intel.zip
pack() { (cd dist && rm -f "$zip" && ditto -c -k --keepParent ATSB-Flasher.app "$zip"); }
pack
[ -z "${ATSB_SIGN_IDENTITY:-}" ] || codesign --verify --deep --strict dist/ATSB-Flasher.app
if [ -n "${ATSB_NOTARY_PROFILE:-}" ]; then
  xcrun notarytool submit "dist/$zip" --keychain-profile "$ATSB_NOTARY_PROFILE" \
    --keychain "$HOME/Library/Keychains/login.keychain-db" --wait
  xcrun stapler staple dist/ATSB-Flasher.app      # fails if Apple did not accept it
  spctl --assess --type execute dist/ATSB-Flasher.app
  pack                                            # again, now with the ticket inside
fi
$py scripts/verify_release.py dist/ATSB-Flasher.app "$zip"
echo "BUILD OK"
