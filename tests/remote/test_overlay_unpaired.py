"""Playlist mode: the pairing overlay appears by itself while no phone is paired."""
from dataclasses import replace
from fastapi.testclient import TestClient
from remote.main import create_app

LOCAL = dict(base_url="http://127.0.0.1:8080", client=("127.0.0.1", 1))


def test_overlay_shows_while_unpaired_and_hides_once_paired(settings):
    app = create_app(replace(settings, overlay_unpaired=True))
    local = TestClient(app, **LOCAL)
    assert local.get("/api/overlay-state").json() == {"visible": True}
    p = app.state.security.pairing
    assert TestClient(app, client=("192.168.1.50", 1)).post("/api/pair", json={"code": p.code, "pin": p.pin}).status_code == 200
    assert local.get("/api/overlay-state").json() == {"visible": False}


def test_overlay_stays_hidden_without_playlist_mode(settings):
    assert TestClient(create_app(settings), **LOCAL).get("/api/overlay-state").json() == {"visible": False}
