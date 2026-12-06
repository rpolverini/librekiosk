#!/usr/bin/env bash
# Build dist/librekiosk-amd64.iso. Needs a Debian 13 host with live-build, as root; use `make build-iso` elsewhere.
set -euo pipefail
cd "$(dirname "$0")/.."
[ "$(uname)" = Linux ] && command -v lb >/dev/null || { echo "needs Linux with a recent live-build; run make build-iso (Docker) instead" >&2; exit 1; }
[ "$(id -u)" = 0 ] || { echo "run as root (make build-iso-native-debian uses sudo)" >&2; exit 1; }
# live-build uses the host distribution's archive; on Ubuntu it tries the nonexistent trixie suite and fails.
grep -qx 'ID=debian' /etc/os-release 2>/dev/null || {
	echo "needs a Debian host (Ubuntu/other distros: run make build-iso, which uses Docker)" >&2; exit 1; }

# Build in a throwaway copy so the git tree stays clean; the hook installs from /opt/librekiosk.
rm -rf build && mkdir -p build dist
cp -r live-build/. build/
stage=build/config/includes.chroot/opt/librekiosk
mkdir -p "$stage/live-build/config"
cp -r installer config components "$stage/"
mkdir -p "$stage/scripts" && cp -r scripts/components "$stage/scripts/"
# Your own librekiosk.yml (git-ignored) wins over the shipped example.
[ -f librekiosk.yml ] && cp librekiosk.yml "$stage/librekiosk.yml" || cp librekiosk_example.yml "$stage/librekiosk.yml"
cp -r live-build/config/package-lists live-build/config/branding "$stage/live-build/config/"
# On-device operations guide + docs, installed to /usr/share/doc/librekiosk by install.sh.
cp README-operations.md "$stage/" && cp -r docs "$stage/"

( cd build && lb clean --purge >/dev/null 2>&1 || true; lb config && lb build )

cp build/live-image-amd64.hybrid.iso dist/librekiosk-amd64.iso
( cd dist && sha256sum librekiosk-amd64.iso > librekiosk-amd64.iso.sha256 )
echo "built dist/librekiosk-amd64.iso"
