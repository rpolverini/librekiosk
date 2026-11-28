# LibreKiosk Remote

Phone web remote for LibreKiosk: touchpad, D-pad, keyboard, browser shortcuts and volume, over the LAN, no app to install.
Full documentation: [docs/components/remote.md](../../docs/components/remote.md). Origin: "LibreKiosk Remote MVP 0.1" (MIT, same license, see `LICENSE`).

    remote/main.py        HTTP API + phone UI (FastAPI)     remote/websocket.py   authenticated control channel
    remote/security.py    pairing, sessions, rate limits    remote/config.py      settings from /etc/librekiosk/remote.env
    remote/input/         xdotool mouse/keyboard, volume    remote/browser/       browser keyboard shortcuts, open URL
    remote/discovery/     LAN addresses, mDNS name, QR      remote/overlay.py     Tk QR/PIN panel (X11)
    remote/static/        phone web UI

`discovery/` has no dependency on `input/` or `browser/`; it can be split into its own component later.

## Dependencies (production: Debian packages, see `live-build/config/package-lists/remote.list.chroot`)

| Package | Use | License |
|---|---|---|
| python3-fastapi (+ starlette, pydantic) | HTTP/WebSocket API | MIT / BSD-3 / MIT |
| python3-uvicorn, python3-websockets | server | BSD-3 |
| python3-psutil | network interfaces | BSD-3 |
| python3-qrcode | QR matrix | BSD-3 |
| python3-tk | overlay | PSF/Tcl |
| xdotool | input injection | BSD-3 |
| xclip | clipboard paste for Unicode text | GPL-2+ (separate program) |
| xbindkeys | Ctrl+Alt+R shortcut | GPL-2+ (separate program) |
| avahi-daemon | `<hostname>.local` | LGPL-2.1+ (separate program) |

`requirements.txt` lists the same Python libraries for development/tests with pip only (`make test-remote`); it is not used in production. Pillow and the MVP's virtualenv were dropped.
