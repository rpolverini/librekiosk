import sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "components" / "remote"))

from remote.config import Settings  # noqa: E402


@pytest.fixture
def settings(tmp_path):
    return Settings(state_dir=str(tmp_path / "state"))


@pytest.fixture
def calls(monkeypatch):
    """Capture every external command instead of running it (no X11 needed)."""
    log = []
    fake = lambda s, args, data=None, timeout=3.0: log.append(args)
    monkeypatch.setattr("remote.input.run", fake)
    monkeypatch.setattr("remote.browser.run", fake)
    return log
