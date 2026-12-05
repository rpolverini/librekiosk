#!/usr/bin/env bash
# Install or update LibreKiosk Remote. Idempotent; also the "update" path. Never touches the YAML.
# Usage: sudo scripts/components/install-remote.sh
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
[ "$(id -u)" = 0 ] || { echo "run as root: sudo $0" >&2; exit 1; }
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
DEST=/opt/librekiosk/components/remote

grep -vh '^\s*\(#\|$\)' "$ROOT/live-build/config/package-lists/remote.list.chroot" | xargs apt-get install -y

# Application code (skipped when running from the staged copy inside the ISO: source == destination).
mkdir -p "$DEST"
if [ ! "$ROOT/components/remote" -ef "$DEST" ]; then
  rm -rf "$DEST/remote"
  cp -a "$ROOT/components/remote/remote" "$DEST/remote"
  cp "$ROOT/components/remote/requirements.txt" "$ROOT/components/remote/LICENSE" "$DEST/"
  find "$DEST" -name __pycache__ -prune -exec rm -rf {} +
fi

install -Dm755 "$ROOT/config/bin/librekiosk-remote-qr" /usr/local/bin/librekiosk-remote-qr
install -Dm755 "$ROOT/scripts/components/doctor-remote.sh" /usr/local/bin/librekiosk-doctor-remote
install -Dm644 "$ROOT/config/openbox/remote.xbindkeysrc" /etc/xdg/openbox/librekiosk-remote.xbindkeysrc
install -Dm644 "$ROOT/config/systemd/librekiosk-remote.service" /etc/systemd/system/librekiosk-remote.service
# Openbox autostart/menu are shared files owned by installer/install.sh; refresh them so the Remote hooks exist.
install -Dm644 "$ROOT/config/openbox/autostart" /etc/xdg/openbox/autostart
install -Dm644 "$ROOT/config/openbox/menu.xml" /etc/xdg/openbox/menu.xml

# Reads components.remote from /etc/librekiosk/librekiosk.yml, writes remote.env and enables/disables the service.
if [ -x /usr/local/bin/librekiosk-configure ]; then /usr/local/bin/librekiosk-configure
else "$ROOT/installer/configure.sh"; fi
echo "Remote installed in $DEST. Enabled only if components.remote.enabled is true in /etc/librekiosk/librekiosk.yml."
echo "Log out/in (or reboot) to start the overlay; check: librekiosk-doctor-remote"
