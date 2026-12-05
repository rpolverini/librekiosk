import re
import subprocess
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[2]


def test_scripts_parse():
    for f in ["components/playlist/librekiosk-playlist", "scripts/components/install-playlist.sh",
              "installer/configure.sh", "installer/install.sh"]:
        assert subprocess.run(["bash", "-n", str(ROOT / f)]).returncode == 0, f


def test_example_yaml_playlist_off_by_default():
    p = yaml.safe_load((ROOT / "librekiosk_example.yml").read_text())["components"]["playlist"]
    r = yaml.safe_load((ROOT / "librekiosk_example.yml").read_text())["components"]["playlist_raindrop"]
    assert p["enabled"] is False and r["enabled"] is False


def test_autostart_picks_mpv_or_brave():
    auto = (ROOT / "config/openbox/autostart").read_text()
    assert 'LK_PLAYLIST:-0}" = 1' in auto and auto.count("librekiosk-browser &") == 1
    assert (ROOT / "components/playlist/librekiosk-playlist").stat().st_mode & 0o111


def test_raindrop_extension_id_in_policy():
    assert "ldgfbffkinooeloadekpmfoklnobpien;" in (ROOT / "installer/configure.sh").read_text()
