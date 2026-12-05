#!/usr/bin/env bash
# Install or update the LibreKiosk Playlist component (mpv + player script). Idempotent; never touches the YAML.
# Usage: sudo scripts/components/install-playlist.sh
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
[ "$(id -u)" = 0 ] || { echo "run as root: sudo $0" >&2; exit 1; }
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
DEST=/opt/librekiosk/components/playlist

grep -vh '^\s*\(#\|$\)' "$ROOT/live-build/config/package-lists/playlist.list.chroot" | xargs apt-get install -y
# Skipped when running from the staged copy inside the ISO: source == destination.
if [ ! "$ROOT/components/playlist" -ef "$DEST" ]; then
  install -Dm755 "$ROOT/components/playlist/librekiosk-playlist" "$DEST/librekiosk-playlist"
fi
# Autostart is shared (owned by installer/install.sh): refresh it so the mpv-or-Brave switch exists.
install -Dm644 "$ROOT/config/openbox/autostart" /etc/xdg/openbox/autostart
if [ -x /usr/local/bin/librekiosk-configure ]; then /usr/local/bin/librekiosk-configure
else "$ROOT/installer/configure.sh"; fi
echo "Playlist installed. It runs instead of Brave only if components.playlist.enabled is true; log out/in to apply."
