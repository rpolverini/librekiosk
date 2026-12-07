#!/usr/bin/env bash
# Validate the LibreKiosk YAML, then apply it. Idempotent; also runs at every boot.
# Usage: configure.sh [--check] [file]
set -euo pipefail

CHECK=0
[ "${1:-}" = --check ] && { CHECK=1; shift; }
CONF=${1:-/etc/librekiosk/librekiosk.yml}
[ -r "$CONF" ] || { echo "librekiosk: cannot read $CONF" >&2; exit 1; }

# Validation happens before anything is touched: a bad file applies nothing.
vars=$(python3 -I - "$CONF" <<'PY'
import ipaddress, os, re, shlex, sys, uuid, yaml

def load(p):
    with open(p) as f:
        d = yaml.safe_load(f) or {}
    if not isinstance(d, dict):
        sys.exit(f"{p}: top level must be a mapping")
    return d

c = load(sys.argv[1])

def get(path, typ, default, src=c):
    n = src
    for k in path.split("."):
        n = n.get(k) if isinstance(n, dict) else None
    if n is None:
        return default
    if not isinstance(n, typ):
        sys.exit(f"{path}: expected {typ.__name__}")
    return n

host = get("system.hostname", str, "librekiosk")
if "{id}" in host:  # last 6 hex digits of the first NIC's MAC: stable and unique per PC
    macs = sorted(open(f"/sys/class/net/{n}/address").read().strip() for n in os.listdir("/sys/class/net") if n != "lo")
    host = host.replace("{id}", (macs[0].replace(":", "")[-6:] if macs else "000000"))
user = get("system.user", str, "libre")
home = get("browser.homepage", str, "https://carteleria.ha.com.ar/tv000000/index.html")
if not re.fullmatch(r"[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?", host):
    sys.exit("system.hostname: invalid hostname")
if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", user):
    sys.exit("system.user: invalid user name")
if not re.match(r"https?://\S+$", home):
    sys.exit("browser.homepage: must be an http(s) URL")

prof = get("browser.profile", str, "persistent")
if prof not in ("persistent", "locked"):
    sys.exit("browser.profile: must be persistent or locked")

maxvol = get("system.max_volume", int, 100)   # >100 = PipeWire software gain
if isinstance(maxvol, bool) or not 100 <= maxvol <= 150:
    sys.exit("system.max_volume: must be an integer 100-150")
vol = get("system.volume", int, 40)
if isinstance(vol, bool) or not 0 <= vol <= maxvol:
    sys.exit(f"system.volume: must be an integer 0-{maxvol} (system.max_volume)")
engine = get("browser.engine", str, "brave")
if engine not in ("brave", "chrome"):
    sys.exit("browser.engine: must be brave or chrome")

ssid = get("wifi.ssid", str, "")
psk = get("wifi.password", str, "")
sf = get("wifi.secrets_file", str, "")
if sf:
    try:
        sec = load(sf)
        ssid, psk = get("wifi.ssid", str, ssid, sec), get("wifi.password", str, psk, sec)
    except FileNotFoundError:
        print(f"librekiosk: secrets_file {sf} not found, using librekiosk.yml values", file=sys.stderr)
wifi_on = get("wifi.enabled", bool, False) and bool(ssid) and psk != "CHANGE_ME"
if "\n" in ssid + psk:
    sys.exit("wifi: ssid/password must be single-line")

b = lambda p, d: int(get(p, bool, d))

def ival(path, lo, hi, d):
    v = get(path, int, d)
    if isinstance(v, bool) or not lo <= v <= hi:
        sys.exit(f"{path}: must be an integer {lo}-{hi}")
    return v

R = "components.remote."
rhost = get(R + "server.host", str, "0.0.0.0")
try:
    ipaddress.ip_address(rhost)
except ValueError:
    sys.exit(R + "server.host: must be an IP address (0.0.0.0 = all interfaces)")
if get(R + "security.pairing", bool, True) is not True:
    sys.exit(R + "security.pairing: pairing cannot be disabled")
P = "components.playlist."
pfolder = get(P + "folder", str, f"/home/{user}/Videos")
if not re.fullmatch(r"/[\w ./@+-]*", pfolder) or ".." in pfolder:
    sys.exit(P + "folder: must be an absolute path (letters, digits, space and ./@+-)")
playlist_on = get(P + "enabled", bool, False)
RD = "components.playlist_raindrop."
raindrop_on = get(RD + "enabled", bool, False)
raindrop_url = get(RD + "url", str, "https://app.raindrop.io/")
if not re.match(r"https?://\S+$", raindrop_url):
    sys.exit(RD + "url: must be an http(s) URL")
if raindrop_on and playlist_on:
    sys.exit("components.playlist and components.playlist_raindrop cannot both be enabled")
if raindrop_on:
    home = raindrop_url   # Brave starts on Raindrop instead of browser.homepage
if "session_timeout" in (get(R + "security", dict, {})):
    sys.exit(R + "security.session_timeout was renamed session_timeout_hours (hours; 0 = never expires)")
out = dict(
    LK_HOSTNAME=host, LK_USER=user, LK_HOMEPAGE=home,
    LK_FULLSCREEN=b("browser.fullscreen", False),
    LK_ADDRESS_BAR=b("browser.show_address_bar", False),
    LK_TABS=b("browser.show_tabs", False),
    LK_RESTART=b("browser.restart_on_crash", True),
    LK_SHIELDS=b("browser.shields", True),
    LK_KDECONNECT=b("kdeconnect.enabled", True),
    LK_NO_BLANK=b("system.disable_screen_blanking", True),
    LK_NO_SUSPEND=b("system.disable_suspend", True),
    LK_VOLUME=vol, LK_PROFILE=prof, LK_BROWSER=engine, LK_BOOKMARKS=b("browser.show_bookmarks_bar", False),
    LK_REMOTE_MAX_VOLUME=maxvol,
    LK_WIFI=int(wifi_on), LK_SSID=ssid, LK_PSK=psk,
    LK_WIFI_AUTO=b("wifi.autoconnect", True),
    LK_WIFI_UUID=uuid.uuid5(uuid.NAMESPACE_DNS, "librekiosk-wifi"),
    LK_PLAYLIST=int(playlist_on), LK_PLAYLIST_FOLDER=pfolder, LK_PLAYLIST_SHUFFLE=b(P + "shuffle", False),
    LK_RAINDROP=int(raindrop_on),
    LK_REMOTE=b(R + "enabled", False), LK_REMOTE_HOST=rhost,
    LK_REMOTE_OVERLAY_UNPAIRED=int(playlist_on and get(R + "enabled", bool, False)),
    LK_REMOTE_PORT=ival(R + "server.port", 1024, 65535, 8080),
    LK_REMOTE_MDNS=b(R + "discovery.mdns", True), LK_REMOTE_QR=b(R + "discovery.qr", True),
    LK_REMOTE_ETHERNET=b(R + "network.ethernet", True), LK_REMOTE_WIFI=b(R + "network.wifi", True),
    LK_REMOTE_TOUCHPAD=b(R + "interface.touchpad", True), LK_REMOTE_DPAD=b(R + "interface.dpad", True),
    LK_REMOTE_KEYBOARD=b(R + "interface.keyboard", True),
    LK_REMOTE_POWER_BUTTONS=b(R + "interface.power_buttons", True),
    LK_REMOTE_PIN_REQUIRED=b(R + "security.pin_required", True),
    LK_REMOTE_SESSION_TIMEOUT=ival(R + "security.session_timeout_hours", 0, 87600, 12) * 3600,
)
for k, v in out.items():
    print(f"{k}={shlex.quote(str(v))}")
PY
) || { echo "librekiosk: invalid config $CONF, nothing applied" >&2; exit 1; }
eval "$vars"

if [ "$CHECK" = 1 ]; then echo "librekiosk: $CONF OK"; exit 0; fi

systemd_up() { [ -d /run/systemd/system ]; }   # false inside live-build chroot

# Shell-sourceable settings for the Openbox autostart and browser wrapper (no secrets).
install -d /etc/librekiosk
for v in LK_HOMEPAGE LK_FULLSCREEN LK_ADDRESS_BAR LK_TABS LK_RESTART LK_KDECONNECT LK_NO_BLANK LK_VOLUME LK_PROFILE LK_BROWSER; do
  printf '%s=%q\n' "$v" "${!v}"
done > /etc/librekiosk/env

# Hostname
if [ "$(cat /etc/hostname 2>/dev/null || true)" != "$LK_HOSTNAME" ]; then
  if systemd_up; then hostnamectl set-hostname "$LK_HOSTNAME"; else echo "$LK_HOSTNAME" > /etc/hostname; fi
  if grep -q '^127\.0\.1\.1' /etc/hosts; then
    sed -i "s/^127\.0\.1\.1.*/127.0.1.1\t$LK_HOSTNAME/" /etc/hosts
  else
    printf '127.0.1.1\t%s\n' "$LK_HOSTNAME" >> /etc/hosts
  fi
fi

# Automatic graphical login
install -d /etc/lightdm/lightdm.conf.d
printf '[Seat:*]\nautologin-user=%s\nautologin-session=openbox\nautologin-user-timeout=0\n' \
  "$LK_USER" > /etc/lightdm/lightdm.conf.d/50-librekiosk.conf

# Suspend/hibernate
units="sleep.target suspend.target hibernate.target hybrid-sleep.target"
if [ "$LK_NO_SUSPEND" = 1 ]; then
  systemctl mask --quiet $units
else
  systemctl unmask --quiet $units
fi

# Browser policy (Brave and Chrome read the same keys; each ignores the other's): bookmarks bar,
# plus Shields off and the Raindrop.io extension when asked.
python3 -I -c '
import json, sys
p = {"BookmarkBarEnabled": sys.argv[3] == "1"}
if sys.argv[1] == "0": p["BraveShieldsDisabledForUrls"] = ["https://*", "http://*"]
if sys.argv[2] == "1": p["ExtensionInstallForcelist"] = ["ldgfbffkinooeloadekpmfoklnobpien;https://clients2.google.com/service/update2/crx"]
print(json.dumps(p))' "$LK_SHIELDS" "$LK_RAINDROP" "$LK_BOOKMARKS" > /tmp/librekiosk-policy.$$
for d in /etc/brave/policies/managed /etc/opt/chrome/policies/managed; do
  install -d "$d"; install -m 644 /tmp/librekiosk-policy.$$ "$d/librekiosk.json"
done
rm -f /tmp/librekiosk-policy.$$

# Playlist component: the Openbox autostart starts mpv instead of Brave when LK_PLAYLIST=1.
for v in ${!LK_PLAYLIST*}; do printf '%s=%q\n' "$v" "${!v}"; done > /etc/librekiosk/playlist.env
if [ "$LK_PLAYLIST" = 1 ] && id "$LK_USER" >/dev/null 2>&1; then install -d -o "$LK_USER" "$LK_PLAYLIST_FOLDER"; fi

# Wi-Fi: a NetworkManager profile (root-only, holds the PSK). NM handles reconnects;
# if this network is absent, nm-applet in the session lets the user pick another.
nm=/etc/NetworkManager/system-connections/librekiosk-wifi.nmconnection
if [ "$LK_WIFI" = 1 ]; then
  ( umask 077
    {
      printf '[connection]\nid=librekiosk-wifi\nuuid=%s\ntype=wifi\nautoconnect=%s\nautoconnect-retries=0\n' \
        "$LK_WIFI_UUID" "$([ "$LK_WIFI_AUTO" = 1 ] && echo true || echo false)"
      printf '\n[wifi]\nmode=infrastructure\nssid=%s\n' "$LK_SSID"
      [ -n "$LK_PSK" ] && printf '\n[wifi-security]\nkey-mgmt=wpa-psk\npsk=%s\n' "$LK_PSK"
      printf '\n[ipv4]\nmethod=auto\n\n[ipv6]\nmethod=auto\n'
    } > "$nm.tmp" )
  mv "$nm.tmp" "$nm"
else
  rm -f "$nm"
fi
if systemd_up && systemctl is-active -q NetworkManager; then nmcli connection reload || true; fi

# Remote component: env file (validated values only: IP, integers, 0/1), run-as user, enable/disable.
# The unit itself is installed by scripts/components/install-remote.sh; nothing happens if it is absent.
for v in ${!LK_REMOTE*}; do printf '%s=%s\n' "$v" "${!v}"; done > /etc/librekiosk/remote.env
unit=/etc/systemd/system/librekiosk-remote.service
if [ -f "$unit" ]; then
  home=$(getent passwd "$LK_USER" | cut -d: -f6 || true)
  uid=$(id -u "$LK_USER" 2>/dev/null || true)
  if [ -n "$home" ] && [ -n "$uid" ]; then
    install -d "$unit.d"
    # XDG_RUNTIME_DIR cannot use systemd's %U here: for a system unit it always expands to 0,
    # not to User=. Without the real UID wpctl cannot reach the user's PipeWire socket.
    printf '[Service]\nUser=%s\nEnvironment=XAUTHORITY=%s/.Xauthority XDG_RUNTIME_DIR=/run/user/%s\n' \
      "$LK_USER" "$home" "$uid" > "$unit.d/10-librekiosk.conf"
  else
    echo "librekiosk: user $LK_USER does not exist yet; Remote not enabled" >&2; LK_REMOTE=0
  fi
  systemd_up && systemctl daemon-reload
  if [ "$LK_REMOTE" = 1 ]; then
    systemctl enable --quiet librekiosk-remote.service
    [ "$LK_REMOTE_MDNS" = 1 ] && systemctl enable --quiet avahi-daemon.service 2>/dev/null || true
    systemd_up && systemctl try-restart --no-block librekiosk-remote.service || true
  else
    systemctl disable --quiet librekiosk-remote.service
    systemd_up && systemctl stop --no-block librekiosk-remote.service || true
  fi
fi

echo "librekiosk: configuration applied"
