#!/usr/bin/env bash
# Remove LibreKiosk Remote. Keeps /etc/librekiosk/librekiosk.yml, APT packages and (unless --purge) paired sessions.
# Usage: sudo scripts/components/uninstall-remote.sh [--purge]
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "run as root: sudo $0" >&2; exit 1; }

systemctl disable --now --quiet librekiosk-remote.service 2>/dev/null || true
pkill -f 'remote.overlay' 2>/dev/null || true
pkill -f librekiosk-remote.xbindkeysrc 2>/dev/null || true
rm -rf /etc/systemd/system/librekiosk-remote.service /etc/systemd/system/librekiosk-remote.service.d \
       /opt/librekiosk/components/remote /usr/local/bin/librekiosk-remote-qr /usr/local/bin/librekiosk-doctor-remote \
       /etc/xdg/openbox/librekiosk-remote.xbindkeysrc /etc/librekiosk/remote.env
[ "${1:-}" = --purge ] && rm -rf /var/lib/librekiosk/remote
systemctl daemon-reload 2>/dev/null || true
echo "Remote removed. Set components.remote.enabled: false in /etc/librekiosk/librekiosk.yml so a later 'make install' does not reinstall it."
echo "APT packages (xdotool, avahi-daemon, ...) were left in place; remove them with apt if nothing else needs them."
