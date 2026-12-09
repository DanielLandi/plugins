"""Render, loudness and the music mix on a real (3-second) film.

Run with `uv run pytest -q -m engine tests/explainer-videos/test_ev_finish_e2e.py`. The engine is installed once per run into a
temporary install folder; its packages are seeded from music-video's installed engine when the pins match."""
import json
import os
import subprocess
import sys

import pytest

from ev_fixtures import ENTRY, REAL_MV_INSTALL
from explainer import finish, timeline
from test_ev_engine_e2e import _take
from test_ev_timeline import script_of, video

pytestmark = pytest.mark.engine


@pytest.fixture(scope="module")
def installed(tmp_path_factory):
    root = tmp_path_factory.mktemp("ev-finish")
    env = {**os.environ, "EV_INSTALL_DIR": str(root), "MV_INSTALL_DIR": str(REAL_MV_INSTALL),
           "EV_SETTINGS": str(root / "settings.json")}
    env.pop("EXPLAINER_VIDEOS_HOME", None)
    r = subprocess.run([sys.executable, str(ENTRY), "doctor", "--no-keys"], env=env, capture_output=True,
                       text=True, encoding="utf-8")
    assert r.returncode == 0, r.stdout + r.stderr
    return root


@pytest.fixture
def film(ev_ws, installed, monkeypatch, ev_mp3):
    monkeypatch.setenv("EV_INSTALL_DIR", str(installed))
    monkeypatch.setenv("MV_INSTALL_DIR", str(REAL_MV_INSTALL))
    v = video(ev_ws, script_of(("Blue", ["The sky is blue."])))
    _take(v, ["The sky is blue."], ev_mp3)  # a 2-second tone
    timeline.build(v, None)
    return v


def test_final_render_meets_loudness(film):
    out = finish.render(film, "final", None, None)
    assert out.name == "video.mp4" and out.parent.parent == film.results  # in today's film folder
    lufs, peak = finish.measure(out)
    assert lufs == pytest.approx(-14.0, abs=0.5)
    assert peak <= -1.5
    tl = json.loads(film.timeline_path(None).read_text(encoding="utf-8"))
    assert finish._duration(out) == pytest.approx(tl["total"] / tl["fps"], abs=0.1)
    assert finish.sheets(out, film.work / "sheets")  # a 3-second film still has its first frame


def test_music_mix_names_and_stays_under_the_peak(film, tmp_path):
    final = finish.render(film, "final", None, "sky.next")
    bed = tmp_path / "bed.mp3"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", "1",
                    "-c:a", "libmp3lame", str(tmp_path / "quiet.mp3")], check=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=330:sample_rate=44100",
                    "-t", "40", "-c:a", "libmp3lame", str(tmp_path / "tone.mp3")], check=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(tmp_path / "quiet.mp3"), "-i", str(tmp_path / "tone.mp3"),
                    "-filter_complex", "[0][1]concat=n=2:v=0:a=1", str(bed)], check=True)  # 1 s of silence, then a tone
    out = finish.music(film, bed, None, "sky.next")
    assert out == final.with_name("sky.next.music.mp4")
    lufs, peak = finish.measure(out)
    assert peak <= -1.0
    assert lufs == pytest.approx(-14.0, abs=0.5)
    assert finish._duration(out) == pytest.approx(finish._duration(final), abs=0.1)
