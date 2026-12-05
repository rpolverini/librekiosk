import os
import shutil
import subprocess
import sys
import pytest
from conftest import ROOT
from remote.config import Settings


def test_defaults():
    s = Settings.from_env({})
    assert (s.host, s.port, s.pin_required, s.session_timeout) == ("0.0.0.0", 8080, True, 43200)
    assert s.touchpad and s.dpad and s.keyboard


def test_env_overrides():
    s = Settings.from_env({"LK_REMOTE_PORT": "9000", "LK_REMOTE_PIN_REQUIRED": "0", "LK_REMOTE_DPAD": "0",
                           "LK_REMOTE_SESSION_TIMEOUT": "60", "DISPLAY": ":1", "XAUTHORITY": "/h/.Xauthority"})
    assert (s.port, s.pin_required, s.dpad, s.session_timeout, s.display) == (9000, False, False, 60, ":1")


def check(tmp_path, yaml_text):
    f = tmp_path / "c.yml"
    f.write_text(yaml_text)
    return subprocess.run(["bash", str(ROOT / "installer/configure.sh"), "--check", str(f)],
                          capture_output=True, text=True,
                          env={**os.environ, "PATH": os.path.dirname(sys.executable) + os.pathsep + os.environ["PATH"]})  # python3 with yaml


needs = pytest.mark.skipif(not shutil.which("bash"), reason="bash required")


@needs
def test_example_yaml_is_valid(tmp_path):
    pytest.importorskip("yaml")
    r = check(tmp_path, (ROOT / "librekiosk_example.yml").read_text().replace("{id}", "x"))
    assert r.returncode == 0, r.stderr


@needs
@pytest.mark.parametrize("snippet,msg", [
    ("components:\n  remote:\n    server: {port: 80}\n", "server.port"),
    ("components:\n  remote:\n    server: {host: banana}\n", "server.host"),
    ("components:\n  remote:\n    security: {pairing: false}\n", "pairing"),
    ("components:\n  remote:\n    security: {session_timeout: 5}\n", "renamed"),
    ("components:\n  remote:\n    security: {session_timeout_hours: -1}\n", "session_timeout_hours"),
    ("components:\n  playlist: {enabled: true}\n  playlist_raindrop: {enabled: true}\n", "cannot both"),
    ("components:\n  playlist_raindrop: {url: ftp://x}\n", "playlist_raindrop.url"),
    ("components:\n  remote:\n    enabled: yes please\n", "enabled"),
])
def test_invalid_remote_config_rejected(tmp_path, snippet, msg):
    pytest.importorskip("yaml")
    r = check(tmp_path, snippet)
    assert r.returncode != 0 and msg in r.stderr
