"""Fixtures for the explainer-videos tests (loaded by conftest.py through pytest_plugins)."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import REPO

ENTRY = REPO / "explainer-videos" / "scripts" / "explainer-videos.py"
# music-video's install folder as this machine has it, read before any test isolates it: the engine may seed its
# packages from there (engine tests only).
REAL_MV_INSTALL = Path(os.environ.get("MV_INSTALL_DIR") or (
    Path.home() / "Library" / "Application Support" / "music-video" if sys.platform == "darwin"
    else Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "music-video"))


def _is_ev_test(request) -> bool:
    return request.node.path.name.startswith("test_ev_")


@pytest.fixture(autouse=True)
def ev_isolated(request, tmp_path, monkeypatch):
    """Every test_ev_* test gets its own settings, install and cache folders and no network."""
    if not _is_ev_test(request):
        return
    monkeypatch.delenv("EXPLAINER_VIDEOS_HOME", raising=False)
    monkeypatch.setenv("EV_SETTINGS", str(tmp_path / "ev-settings.json"))
    monkeypatch.setenv("EV_INSTALL_DIR", str(tmp_path / "ev-install"))
    monkeypatch.setenv("EV_CACHE_DIR", str(tmp_path / "ev-cache"))
    monkeypatch.setenv("EV_KEYS_FILE", str(tmp_path / "ev-keys" / "keys.env"))
    monkeypatch.setenv("MV_INSTALL_DIR", str(tmp_path / "mv-install"))  # never seed from the real one by accident
    for var in ("ELEVENLABS_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    import socket

    real_connect, real_create = socket.socket.connect, socket.create_connection

    def loopback(address) -> bool:
        return isinstance(address, tuple) and address[0] in ("127.0.0.1", "::1", "localhost")

    def blocked_connect(self, address, *args, **kwargs):  # a test's own local server (the notes page) stays reachable
        if loopback(address):
            return real_connect(self, address, *args, **kwargs)
        raise OSError("tests run offline")

    def blocked_create(address, *args, **kwargs):
        if loopback(address):
            return real_create(address, *args, **kwargs)
        raise OSError("tests run offline")
    monkeypatch.setattr(socket.socket, "connect", blocked_connect)
    monkeypatch.setattr(socket, "create_connection", blocked_create)


@pytest.fixture
def ev_real_mv_install() -> Path:
    """music-video's real install folder (for engine tests that seed from it)."""
    return REAL_MV_INSTALL


@pytest.fixture
def run_ev():
    """Run the entry script with this interpreter; returns the CompletedProcess (text, utf-8)."""
    def run(*args, **kwargs):
        return subprocess.run([sys.executable, str(ENTRY), *map(str, args)], capture_output=True, text=True,
                              encoding="utf-8", **kwargs)
    return run


@pytest.fixture
def ev_ws(tmp_path):
    """A workspace under an accented, spaced path, with its results in another folder."""
    from explainer.workspace import init_workspace
    return init_workspace(tmp_path / "Vídeos" / "My Explainers", tmp_path / "Filmes finais")


@pytest.fixture
def ev_mp3():
    """Make a small speech-level mp3 (a sine tone) with ffmpeg; skips the test when ffmpeg is missing."""
    import shutil
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg not installed")

    def make(seconds: float = 1.0) -> bytes:
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "tone.mp3"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i",
                            "sine=frequency=220:sample_rate=44100", "-af", "volume=3", "-t", str(seconds),
                            "-ac", "1", "-c:a", "libmp3lame", "-b:a", "128k", "-y", str(out)], check=True)
            return out.read_bytes()

    return make
