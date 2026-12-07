"""Runtime settings. The single source of truth is components.remote in librekiosk.yml;
librekiosk-configure validates it and writes /etc/librekiosk/remote.env, which is all this reads."""
from __future__ import annotations
import os
from dataclasses import dataclass


def _bool(env, key, default):
    return env.get(key, "1" if default else "0") == "1"


@dataclass(frozen=True)
class Settings:
    host: str = "0.0.0.0"
    port: int = 8080
    mdns: bool = True
    qr: bool = True
    ethernet: bool = True
    wifi: bool = True
    touchpad: bool = True
    dpad: bool = True
    keyboard: bool = True
    pin_required: bool = True
    max_volume: int = 100             # percent; >100 = software boost
    power_buttons: bool = True        # phone page offers power off / close app
    session_timeout: int = 43200      # seconds; 0 = paired phones never expire
    overlay_unpaired: bool = False    # show the pairing overlay by itself while no phone is paired
    pair_timeout: int = 300           # seconds a QR code / PIN stays valid
    display: str = ":0"
    xauthority: str = ""
    state_dir: str = "/var/lib/librekiosk/remote"

    @classmethod
    def from_env(cls, env=os.environ) -> "Settings":
        g = env.get
        return cls(
            host=g("LK_REMOTE_HOST", cls.host), port=int(g("LK_REMOTE_PORT", cls.port)),
            mdns=_bool(env, "LK_REMOTE_MDNS", True), qr=_bool(env, "LK_REMOTE_QR", True),
            ethernet=_bool(env, "LK_REMOTE_ETHERNET", True), wifi=_bool(env, "LK_REMOTE_WIFI", True),
            touchpad=_bool(env, "LK_REMOTE_TOUCHPAD", True), dpad=_bool(env, "LK_REMOTE_DPAD", True),
            keyboard=_bool(env, "LK_REMOTE_KEYBOARD", True),
            pin_required=_bool(env, "LK_REMOTE_PIN_REQUIRED", True),
            max_volume=int(g("LK_REMOTE_MAX_VOLUME", cls.max_volume)),
            power_buttons=_bool(env, "LK_REMOTE_POWER_BUTTONS", True),
            overlay_unpaired=_bool(env, "LK_REMOTE_OVERLAY_UNPAIRED", False),
            session_timeout=int(g("LK_REMOTE_SESSION_TIMEOUT", cls.session_timeout)),
            display=g("DISPLAY", cls.display), xauthority=g("XAUTHORITY", ""),
            state_dir=g("LK_REMOTE_STATE_DIR", cls.state_dir),
        )
