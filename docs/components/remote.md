# Remote (phone web remote)

A phone opens a web page served by LibreKiosk and controls the mouse, keyboard, browser shortcuts and volume. Nothing to install on the phone.

## Architecture

    phone browser ──HTTP/WebSocket (LAN)──> librekiosk-remote.service ──xdotool/xclip/wpctl──> X11 session (Openbox + Brave)
                                              (python3 -m remote.main, runs as system.user, never root)
    Openbox autostart ──> remote.overlay (Tk QR/PIN panel, hidden) ──127.0.0.1──> same service
    Ctrl+Alt+R / menu ──> librekiosk-remote-qr ──> toggles the panel

- One systemd unit (`config/systemd/librekiosk-remote.service`); `librekiosk-configure` writes a drop-in with `User=` and `XAUTHORITY` for `system.user`, and `DISPLAY=:0`. The service starts at boot; input commands fail with a clear error until the X session exists.
- Code: `/opt/librekiosk/components/remote/`. Config: `/etc/librekiosk/librekiosk.yml` (validated by `librekiosk-configure`, which generates `/etc/librekiosk/remote.env`). State: `/var/lib/librekiosk/remote/sessions.json` (hashed tokens, mode 0600).
- Remote only talks to the display through keyboard/mouse events: it works with any browser and uses no Brave or DevTools API. There is no shell execution; only enumerated actions with validated arguments.
- Discovery (`remote/discovery/`) is independent of control (`input/`, `browser/`).

## Install / update / uninstall

    sudo make install          # full system; installs Remote when components.remote.enabled is true
    sudo make install-remote   # only Remote (idempotent; also the update path: sudo make update-remote)
    sudo make uninstall-remote # or: sudo scripts/components/uninstall-remote.sh --purge  (also deletes paired sessions)
    make doctor-remote         # or: librekiosk-doctor-remote  (also part of librekiosk-doctor)

The ISO build includes Remote (packages and code); it runs only if enabled in the YAML. Uninstall leaves the YAML and APT packages alone; set `enabled: false` afterwards.

## Configuration (`components.remote` in `librekiosk.yml`)

See `librekiosk_example.yml` for the annotated block. After editing: `sudo librekiosk-configure` (restarts the service). Decisions:
- `discovery.hostname` from the proposal was **not** added: the mDNS name is `<system.hostname>.local`, so there is one hostname setting.
- `security.pairing` must be `true` (anything else is rejected). `pin_required: false` is allowed and documented as weaker.
- `server.port` 1024-65535, `security.session_timeout_hours` 0-87600 (default 12; **0 = paired phones never expire**, until unpaired or `/var/lib/librekiosk/remote/sessions.json` is deleted), `server.host` must be an IP.
- `interface.power_buttons` (default `true`) shows two small buttons at the bottom of the phone page: power off, and close the app on screen (Brave, or mpv in playlist mode). `false` hides them and the server refuses the actions. Both ask for confirmation on the phone. The service runs as `system.user` outside the graphical session, so polkit must allow it to power off (checked on real hardware: see Operations).
- Missing `components.remote` = disabled, so existing installs do not change.

## Operations

    systemctl status librekiosk-remote
    sudo systemctl restart librekiosk-remote
    journalctl -u librekiosk-remote -f
    curl http://127.0.0.1:8080/api/health

Troubleshooting: *cursor does not move* → `journalctl` shows `xdotool failed`: X session not up or wrong `XAUTHORITY` (`systemctl show -p Environment librekiosk-remote`). *Phone cannot connect* → same network? Wi-Fi client isolation on guest networks blocks it. *No QR* → press Ctrl+Alt+R, or desktop menu → "Remote: show/hide QR"; `pgrep -af remote.overlay`. *Volume does nothing* → `XDG_RUNTIME_DIR=/run/user/$(id -u) wpctl status` as the session user.

## Network discovery and QR pairing

Addresses are recomputed on every overlay refresh (about 1.2 s): private IPv4 of *up* physical Ethernet/Wi-Fi interfaces (classified from `/sys/class/net`, so Docker/VPN/virtual interfaces are ignored), filtered by `network.ethernet/wifi`. With several active interfaces the panel shows up to two QR codes. `<hostname>.local` is shown as a fallback (Avahi).
Pairing: the panel (hidden by default) shows a QR containing a single-use code plus a 6-digit PIN. Scan, type the PIN, done; the code then rotates and the panel hides. Codes last 5 minutes; 5 wrong attempts invalidate the code; 10 pairing requests/min per IP.

## Security (and limits)

Implemented: single-use pairing code + PIN, hashed persisted session tokens with expiry, WebSocket auth by first message (token never in a URL or log; access log disabled), Origin check, per-socket rate limit (100 msg/s) and disconnect on abuse, strict payload validation, LAN-only (non-private/loopback peers get 403), overlay endpoints reachable only from loopback with a loopback `Host` (blocks DNS rebinding from a web page on the kiosk), systemd hardening.
Limits: **plain HTTP**, so PIN/token can be sniffed on the LAN; no HTTPS or per-device revocation list; "LAN-only" checks the peer address, so do not port-forward it or put a reverse proxy in front; anyone who can see the TV while the panel is shown can pair; a paired phone controls the whole desktop, not only the browser. Never expose it to the Internet or public Wi-Fi. On a live USB, `/var/lib/librekiosk` is not persistent, so phones must re-pair after a reboot. Phone UI strings are Spanish (from the MVP).

## Tests

`make test-remote` (needs pytest, fastapi, httpx, psutil, qrcode, pyyaml): config, health, pairing, token expiry, WebSocket auth, input validation, rate limits, interface discovery, QR, service/unit checks. These run without X11 or systemd.

### Manual tests still required (Debian + X11, Android)
1. `sudo make install-remote && sudo reboot`; `make doctor-remote` all ok; `systemctl show -p User librekiosk-remote` is the session user.
2. Overlay hidden at boot; Ctrl+Alt+R shows it above Brave (also with Brave fullscreen), again hides it.
3. Android Chrome on the same Wi-Fi: scan QR, enter PIN; touchpad, click, scroll, D-pad, text with accents, URL, back/forward/reload, volume.
4. Same with Ethernet-only and with both active; change the network and confirm the QR updates.
5. `http://<hostname>.local:8080/` from the phone (Android mDNS support varies).
6. Wrong PIN x5 invalidates the code; a session older than `session_timeout_hours` is refused; from a non-LAN address the port is refused.
