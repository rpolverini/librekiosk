"""Mouse/keyboard/volume actions. Every payload is validated here; unknown shapes raise ValueError."""
from __future__ import annotations
from remote.input.x11 import run

KEYS = {
    "UP": "Up", "DOWN": "Down", "LEFT": "Left", "RIGHT": "Right", "ENTER": "Return",
    "BACK": "Escape", "SPACE": "space", "TAB": "Tab", "HOME": "Home", "END": "End",
    "PAGEUP": "Prior", "PAGEDOWN": "Next", "BACKSPACE": "BackSpace", "DELETE": "Delete",
}
VOLUME = {"up": "5%+", "down": "5%-"}
MAX_TEXT = 2000


def int_in(v, lo: int, hi: int, name: str) -> int:
    if type(v) is not int or not lo <= v <= hi:   # rejects bool, float, str
        raise ValueError(f"{name}: integer {lo}..{hi} required")
    return v


def mouse_move(s, p: dict):
    dx, dy = int_in(p.get("dx"), -500, 500, "dx"), int_in(p.get("dy"), -500, 500, "dy")
    run(s, ["xdotool", "mousemove_relative", "--", str(dx), str(dy)])


def mouse_click(s, p: dict):
    button, count = int_in(p.get("button", 1), 1, 3, "button"), int_in(p.get("count", 1), 1, 2, "count")
    run(s, ["xdotool", "click", "--repeat", str(count), str(button)])


def mouse_scroll(s, p: dict):
    if p.get("direction") not in ("up", "down"):
        raise ValueError("direction: up or down")
    amount = int_in(p.get("amount", 1), 1, 8, "amount")
    run(s, ["xdotool", "click", "--repeat", str(amount), "4" if p["direction"] == "up" else "5"])


def poweroff(s, p: dict):
    run(s, ["systemctl", "poweroff"])


def quit_app(s, p: dict):
    """Close whatever the kiosk is showing (Brave, Chrome or the playlist's mpv). Wrappers first, or they relaunch it."""
    for name in (["-f", "librekiosk-browser"], ["-f", "librekiosk-playlist"], ["-x", "brave"], ["-x", "chrome"], ["-x", "mpv"]):
        try:
            run(s, ["pkill", *name])   # exit 1 = nothing running under that name: fine
        except RuntimeError:
            pass


def key(s, p: dict):
    if p.get("key") not in KEYS:
        raise ValueError("key not allowed")
    run(s, ["xdotool", "key", "--clearmodifiers", KEYS[p["key"]]])


def text(s, p: dict):
    t = p.get("text")
    if not isinstance(t, str) or not t or len(t) > MAX_TEXT or "\0" in t:
        raise ValueError(f"text: 1..{MAX_TEXT} characters")
    paste(s, t)


def paste(s, t: str):
    """Clipboard paste keeps Unicode intact (xdotool type is unreliable for accents)."""
    run(s, ["xclip", "-selection", "clipboard"], data=t.encode())
    run(s, ["xdotool", "key", "--clearmodifiers", "ctrl+v"])


def volume(s, p: dict):
    d = p.get("direction")
    if d == "mute":
        run(s, ["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"])
    elif d in VOLUME:
        run(s, ["wpctl", "set-volume", "-l", f"{s.max_volume / 100:.2f}", "@DEFAULT_AUDIO_SINK@", VOLUME[d]])
    else:
        raise ValueError("direction: up, down or mute")
