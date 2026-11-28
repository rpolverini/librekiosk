"""Browser control through plain keyboard shortcuts: works with any focused browser, no DevTools, no Brave API."""
from __future__ import annotations
from urllib.parse import urlparse
from remote.input import paste
from remote.input.x11 import run

SHORTCUTS = {
    "browser.back": "alt+Left", "browser.forward": "alt+Right", "browser.reload": "ctrl+r",
    "browser.home": "alt+Home", "browser.fullscreen": "F11", "browser.newtab": "ctrl+t",
    "browser.closetab": "ctrl+w",
}


def shortcut(s, action: str):
    run(s, ["xdotool", "key", "--clearmodifiers", SHORTCUTS[action]])


def open_url(s, p: dict):
    url = p.get("url")
    u = urlparse(url) if isinstance(url, str) and len(url) <= 2048 and url.isprintable() else None
    if not u or u.scheme not in ("http", "https") or not u.netloc:
        raise ValueError("url: a valid http(s) address is required")
    run(s, ["xdotool", "key", "--clearmodifiers", "ctrl+l"])
    paste(s, url)
    run(s, ["xdotool", "key", "Return"])
