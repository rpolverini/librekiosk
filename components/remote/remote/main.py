"""HTTP API + static phone UI. Run: python3 -m remote.main (systemd unit librekiosk-remote.service)."""
from __future__ import annotations
import time
from pathlib import Path
from urllib.parse import urlencode
from fastapi import FastAPI, HTTPException, Request, WebSocket
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from remote import __version__, websocket
from remote.config import Settings
from remote.discovery.network import is_lan_address, local_addresses, mdns_name
from remote.security import Security, WindowLimiter

BASE = Path(__file__).resolve().parent


class State:
    overlay_visible = False   # QR overlay is hidden until Ctrl+Alt+R / the phone button / the menu asks for it


class PairRequest(BaseModel):
    code: str = Field(min_length=10, max_length=100)
    pin: str = Field(default="", max_length=6)


class LanOnly:
    """ASGI middleware: refuse any peer that is not on a private/loopback/link-local address."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            host = (scope.get("client") or ("",))[0]
            if not is_lan_address(host):
                if scope["type"] == "http":
                    await send({"type": "http.response.start", "status": 403, "headers": []})
                    await send({"type": "http.response.body", "body": b"LAN only"})
                else:
                    await send({"type": "websocket.close", "code": 1008})
                return
        await self.app(scope, receive, send)


def create_app(settings: Settings | None = None, security: Security | None = None) -> FastAPI:
    s = settings or Settings.from_env()
    sec = security or Security(s)
    state, pair_limit = State(), WindowLimiter(10, 60)
    app = FastAPI(title="LibreKiosk Remote", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(LanOnly)
    app.state.settings, app.state.security, app.state.ui = s, sec, state
    app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")

    def require_local(request: Request):
        # Loopback peer AND a loopback Host header: a web page in the kiosk's own browser
        # (DNS rebinding) cannot read the PIN or toggle the overlay.
        host = (request.headers.get("host") or "").rsplit(":", 1)[0].strip("[]")
        if not request.client or request.client.host not in ("127.0.0.1", "::1") or host not in ("127.0.0.1", "localhost", "::1"):
            raise HTTPException(403, "local only")

    @app.get("/")
    def index():
        return FileResponse(BASE / "static" / "index.html")

    @app.get("/api/health")
    def health():
        return {"status": "ok", "service": "librekiosk-remote", "version": __version__}

    @app.get("/api/features")
    def features():
        return {k: getattr(s, k) for k in ("touchpad", "dpad", "keyboard", "pin_required", "power_buttons")}

    @app.post("/api/pair")
    def pair(data: PairRequest, request: Request):
        ip = request.client.host if request.client else ""
        if not pair_limit.allow(ip):
            raise HTTPException(429, "too many attempts, wait a minute")
        token = sec.pair(data.code, data.pin)
        if not token:
            raise HTTPException(401, "wrong or expired code/PIN")
        state.overlay_visible = False
        return {"token": token, "expires_in": s.session_timeout}

    @app.post("/api/unpair")
    def unpair(request: Request):
        v = request.headers.get("authorization", "")
        sec.revoke(v[7:].strip() if v.lower().startswith("bearer ") else None)
        return {"ok": True}

    @app.get("/api/overlay-info")
    def overlay_info(request: Request):
        require_local(request)
        p = sec.ensure_pairing()
        urls = [{"interface": a["interface"], "ip": a["ip"],
                 "url": f"http://{a['ip']}:{s.port}/?" + urlencode({"pair": p.code})}
                for a in local_addresses(s.ethernet, s.wifi)]
        return {"urls": urls, "qr": s.qr, "pin": p.pin if s.pin_required else None,
                "mdns": f"http://{mdns_name()}:{s.port}/" if s.mdns else None,
                "expires_in": max(0, int(p.expires - time.time()))}

    @app.get("/api/overlay-state")
    def overlay_state(request: Request):
        require_local(request)
        return {"visible": state.overlay_visible or (s.overlay_unpaired and not sec.has_sessions())}

    @app.post("/api/overlay/toggle")
    def overlay_toggle(request: Request):
        require_local(request)
        state.overlay_visible = not state.overlay_visible
        return {"visible": state.overlay_visible}

    @app.websocket("/ws")
    async def ws_endpoint(ws: WebSocket):
        await websocket.serve(ws, s, sec, state)

    return app


def run():
    import uvicorn
    s = Settings.from_env()
    # access_log off: the pairing code travels in the URL query and must not reach the journal.
    uvicorn.run(create_app(s), host=s.host, port=s.port, access_log=False, log_level="info")


if __name__ == "__main__":
    run()
