import pytest
from dataclasses import replace
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from remote.main import create_app

LAN = ("192.168.1.50", 40000)


@pytest.fixture
def app(settings):
    return create_app(settings)


@pytest.fixture
def client(app):
    return TestClient(app, client=LAN)


def pair(client, app):
    p = app.state.security.pairing
    r = client.post("/api/pair", json={"code": p.code, "pin": p.pin})
    return r.json()["token"]


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_index_served(client):
    assert "LibreKiosk" in client.get("/").text


def test_lan_only(app):
    assert TestClient(app, client=("8.8.8.8", 1)).get("/api/health").status_code == 403
    assert TestClient(app, client=("10.0.0.7", 1)).get("/api/health").status_code == 200


def test_pairing_workflow(client, app):
    p = app.state.security.pairing
    assert client.post("/api/pair", json={"code": p.code, "pin": "bad"}).status_code == 401   # also non-6-digit: still just refused
    r = client.post("/api/pair", json={"code": p.code, "pin": p.pin})
    assert r.status_code == 200 and r.json()["token"]
    again = client.post("/api/pair", json={"code": p.code, "pin": p.pin})
    assert again.status_code == 401                       # single-use
    assert app.state.ui.overlay_visible is False


def test_pair_rate_limit(client, app):
    codes = [client.post("/api/pair", json={"code": "x" * 12, "pin": "1"}).status_code for _ in range(12)]
    assert codes[:10] == [401] * 10 and codes[10] == 429


def test_overlay_is_local_only_and_hidden_by_default(app):
    lan = TestClient(app, client=LAN)
    assert lan.get("/api/overlay-info").status_code == 403
    assert lan.post("/api/overlay/toggle").status_code == 403
    local = TestClient(app, base_url="http://127.0.0.1:8080", client=("127.0.0.1", 1))
    assert local.get("/api/overlay-state").json() == {"visible": False}
    assert local.post("/api/overlay/toggle").json() == {"visible": True}
    info = local.get("/api/overlay-info").json()
    assert info["pin"] and info["qr"] is True
    # DNS rebinding: loopback peer but attacker-controlled Host name
    rebinding = TestClient(app, base_url="http://evil.example:8080", client=("127.0.0.1", 1))
    assert rebinding.get("/api/overlay-info").status_code == 403


def test_overlay_info_no_pin_when_not_required(settings):
    app = create_app(replace(settings, pin_required=False))
    local = TestClient(app, base_url="http://localhost:8080", client=("127.0.0.1", 1))
    assert local.get("/api/overlay-info").json()["pin"] is None


def test_features(client):
    assert client.get("/api/features").json()["touchpad"] is True


def test_unpair_revokes(client, app):
    token = pair(client, app)
    client.post("/api/unpair", headers={"Authorization": f"Bearer {token}"})
    assert not app.state.security.valid(token)


# --- WebSocket -------------------------------------------------------------------------------------

def test_ws_requires_auth_message(client):
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"action": "mouse.click", "payload": {}})
        with pytest.raises(WebSocketDisconnect) as e:
            ws.receive_json()
    assert e.value.code == 4401


def test_ws_rejects_bad_token(client):
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"auth": "nope"})
        with pytest.raises(WebSocketDisconnect) as e:
            ws.receive_json()
    assert e.value.code == 4401


def test_ws_token_in_url_is_not_accepted(client, app):
    token = pair(client, app)
    with client.websocket_connect(f"/ws?token={token}") as ws:
        ws.send_json({"action": "mouse.click", "payload": {}})
        with pytest.raises(WebSocketDisconnect):
            ws.receive_json()


def test_ws_cross_origin_refused(client, app):
    token = pair(client, app)
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws", headers={"origin": "http://evil.example"}) as ws:
            ws.send_json({"auth": token})
            ws.receive_json()


def test_ws_authenticated_actions(client, app, calls):
    token = pair(client, app)
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"auth": token})
        ws.send_json({"action": "mouse.move", "payload": {"dx": 5, "dy": -3}})
        assert ws.receive_json()["ok"] is True
        ws.send_json({"action": "browser.back"})
        assert ws.receive_json()["ok"] is True
        ws.send_json({"action": "rm -rf /"})
        assert ws.receive_json()["ok"] is False
        ws.send_json({"action": "mouse.move", "payload": {"dx": "5; reboot", "dy": 0}})
        assert ws.receive_json()["ok"] is False
    assert calls == [["xdotool", "mousemove_relative", "--", "5", "-3"], ["xdotool", "key", "--clearmodifiers", "alt+Left"]]


def test_ws_session_expiry_closes(client, app, calls):
    token = pair(client, app)
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"auth": token})
        app.state.security.revoke(token)
        ws.send_json({"action": "browser.back"})
        with pytest.raises(WebSocketDisconnect) as e:
            ws.receive_json()
    assert e.value.code == 4401 and calls == []


def test_ws_rate_limit(client, app, calls):
    token = pair(client, app)
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"auth": token})
        for _ in range(240):   # burst is 200; <50 violations keeps the socket open
            ws.send_json({"action": "browser.back"})
        replies = [ws.receive_json() for _ in range(240)]
    assert any(r.get("error") == "rate limit" for r in replies)
    assert len(calls) < 240


def test_ws_abuse_closes_socket(client, app, calls):
    token = pair(client, app)
    with pytest.raises(WebSocketDisconnect) as e:
        with client.websocket_connect("/ws") as ws:
            ws.send_json({"auth": token})
            for _ in range(500):
                ws.send_json({"action": "browser.back"})
            for _ in range(500):
                ws.receive_json()
    assert e.value.code == 4429


def test_disabled_interface_refused(settings, calls):
    app = create_app(replace(settings, touchpad=False))
    c = TestClient(app, client=LAN)
    token = pair(c, app)
    with c.websocket_connect("/ws") as ws:
        ws.send_json({"auth": token})
        ws.send_json({"action": "mouse.click", "payload": {}})
        assert ws.receive_json()["ok"] is False
    assert calls == []


def test_power_actions_gated_by_flag():
    import asyncio
    from dataclasses import replace
    from remote.config import Settings
    from remote.websocket import dispatch
    off = replace(Settings(), power_buttons=False)
    for a in ("system.poweroff", "system.quit_app"):
        assert asyncio.run(dispatch({"action": a}, off, None))["ok"] is False
