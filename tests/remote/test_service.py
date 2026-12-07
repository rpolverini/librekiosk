"""Static checks of the system integration (no systemd/X11 needed)."""
import re
import subprocess
from conftest import ROOT

UNIT = (ROOT / "config/systemd/librekiosk-remote.service").read_text()


def test_unit_never_root_and_hardened():
    assert re.search(r"^User=(?!root)\w+", UNIT, re.M)
    assert "NoNewPrivileges=true" in UNIT and "ProtectSystem=strict" in UNIT
    assert "StateDirectory=librekiosk/remote" in UNIT
    assert "PrivateTmp" not in UNIT          # X11 socket lives in /tmp


def test_unit_paths_match_install_destination():
    assert "/opt/librekiosk/components/remote" in UNIT
    assert "/etc/librekiosk/remote.env" in UNIT
    assert "python3 -m remote.main" in UNIT


def test_runtime_dir_uses_real_uid_not_systemd_percent_u():
    # In a system unit %U always expands to 0, so it cannot point at the session user's PipeWire socket.
    assert "%U" not in UNIT
    conf = (ROOT / "installer/configure.sh").read_text()
    assert "XDG_RUNTIME_DIR=/run/user/" in conf and 'id -u "$LK_USER"' in conf


def test_env_vars_written_by_configure_are_the_ones_config_reads():
    cfg = (ROOT / "components/remote/remote/config.py").read_text()
    conf = (ROOT / "installer/configure.sh").read_text()
    read = set(re.findall(r'"(LK_REMOTE_\w+)"', cfg)) - {"LK_REMOTE_STATE_DIR"}
    written = set(re.findall(r"(LK_REMOTE_\w+)=", conf))
    assert read <= written, read - written


def test_overlay_hidden_default_and_gated():
    auto = (ROOT / "config/openbox/autostart").read_text()
    assert 'LK_REMOTE:-0}" = 1' in auto and "remote.overlay" in auto
    assert "control+alt + r" in (ROOT / "config/openbox/remote.xbindkeysrc").read_text()


def test_scripts_parse_and_no_leftovers():
    for f in ["installer/configure.sh", "installer/install.sh", "installer/doctor.sh", "scripts/build-iso.sh",
              "config/bin/librekiosk-remote-qr", *[f"scripts/components/{n}-remote.sh" for n in ("install", "uninstall", "doctor")]]:
        assert subprocess.run(["bash", "-n", str(ROOT / f)]).returncode == 0, f
    assert not (ROOT / "components/remote/remote/overlay.pyc").exists()
    assert "\\.venv" not in UNIT and "%h" not in UNIT   # nothing in a user's home
