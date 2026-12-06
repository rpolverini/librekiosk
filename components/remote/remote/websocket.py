"""Authenticated control channel. First message must be {"auth": "<token>"}; then {"action", "payload"} messages."""
from __future__ import annotations
import asyncio
from urllib.parse import urlparse
from fastapi import WebSocket, WebSocketDisconnect
from remote import input as inp, browser
from remote.security import RateLimiter

AUTH_TIMEOUT = 5.0
MAX_STRIKES = 50   # rate-limit violations before the socket is dropped

# action -> (feature that must be enabled, handler(settings, payload)); anything else is refused.
def _table():
    t = {
        "mouse.move": ("touchpad", inp.mouse_move), "mouse.click": ("touchpad", inp.mouse_click),
        "mouse.scroll": ("touchpad", inp.mouse_scroll),
        "keyboard.key": ("dpad|keyboard", inp.key), "keyboard.text": ("keyboard", inp.text),
        "browser.url": ("keyboard", browser.open_url), "system.volume": (None, inp.volume),
        "system.poweroff": ("power_buttons", inp.poweroff), "system.quit_app": ("power_buttons", inp.quit_app),
    }
    for name in browser.SHORTCUTS:
        t[name] = (None, lambda s, p, n=name: browser.shortcut(s, n))
    return t


ACTIONS = _table()


def allowed(settings, feature) -> bool:
    return feature is None or any(getattr(settings, f) for f in feature.split("|"))


def origin_ok(ws: WebSocket) -> bool:
    """Reject pages from other sites (cross-site WebSocket hijacking). Non-browser clients send no Origin."""
    origin = ws.headers.get("origin")
    return origin is None or urlparse(origin).netloc == ws.headers.get("host")


async def serve(ws: WebSocket, settings, security, state) -> None:
    if not origin_ok(ws):
        await ws.close(code=1008)
        return
    await ws.accept()
    try:
        first = await asyncio.wait_for(ws.receive_json(), AUTH_TIMEOUT)
        token = first.get("auth") if isinstance(first, dict) else None
    except (asyncio.TimeoutError, ValueError, WebSocketDisconnect, RuntimeError):
        token = None
    if not security.valid(token):
        await ws.close(code=4401)
        return
    bucket, strikes = RateLimiter(rate=100, burst=200), 0
    try:
        while True:
            try:
                msg = await ws.receive_json()
            except ValueError:
                await ws.send_json({"ok": False, "error": "invalid JSON"})
                continue
            if not security.valid(token):   # expired or revoked mid-session
                await ws.close(code=4401)
                return
            if not bucket.allow():
                strikes += 1
                if strikes >= MAX_STRIKES:
                    await ws.close(code=4429)
                    return
                await ws.send_json({"ok": False, "error": "rate limit"})
                continue
            await ws.send_json(await dispatch(msg, settings, state))
    except WebSocketDisconnect:
        pass


async def dispatch(msg, settings, state) -> dict:
    action = msg.get("action") if isinstance(msg, dict) else None
    payload = msg.get("payload") if isinstance(msg, dict) else None
    payload = {} if payload is None else payload
    try:
        if not isinstance(payload, dict):
            raise ValueError("payload must be an object")
        if action == "overlay.toggle":
            state.overlay_visible = not state.overlay_visible
        elif action in ACTIONS and allowed(settings, ACTIONS[action][0]):
            await asyncio.to_thread(ACTIONS[action][1], settings, payload)   # subprocess: keep the loop free
        else:
            raise ValueError("unknown or disabled action")
        return {"ok": True, "action": action}
    except (ValueError, RuntimeError) as e:
        return {"ok": False, "action": action if isinstance(action, str) else None, "error": str(e)[:160]}
