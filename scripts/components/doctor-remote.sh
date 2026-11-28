#!/usr/bin/env bash
# Report-only health check for LibreKiosk Remote (also run by librekiosk-doctor).
rc=0
ok()   { echo "  ok    $*"; }
fail() { echo "  FAIL  $*"; rc=1; }
chk()  { if "${@:2}" >/dev/null 2>&1; then ok "$1"; else fail "$1"; fi; }

[ -r /etc/librekiosk/remote.env ] && . /etc/librekiosk/remote.env
if [ "${LK_REMOTE:-0}" != 1 ]; then echo "Remote: disabled (components.remote.enabled)"; exit 0; fi
port=${LK_REMOTE_PORT:-8080}
echo "Remote:"
chk "code installed" test -d /opt/librekiosk/components/remote/remote
for c in xdotool xclip xbindkeys wpctl; do chk "command $c" command -v "$c"; done
chk "python modules" python3 -c "import fastapi, uvicorn, websockets, psutil, qrcode, tkinter"
chk "service enabled" systemctl is-enabled -q librekiosk-remote.service
chk "service active" systemctl is-active -q librekiosk-remote.service
user=$(systemctl show -p User --value librekiosk-remote.service 2>/dev/null)
if [ -z "$user" ] || [ "$user" = root ]; then fail "service must run as a normal user (User=${user:-unset})"; else ok "service runs as $user"; fi
chk "health endpoint :$port" curl -fsS -m 3 "http://127.0.0.1:$port/api/health"
[ "${LK_REMOTE_MDNS:-1}" = 1 ] && chk "avahi-daemon active" systemctl is-active -q avahi-daemon
if command -v ip >/dev/null; then echo "  addresses: $(ip -4 -o addr show scope global | awk '{print $2"="$4}' | tr '\n' ' ')"; fi
echo "  logs: journalctl -u librekiosk-remote -n 50"
exit $rc
