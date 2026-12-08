"""The installed engine end to end: a new video type-checks and renders stills at its cues, in two languages.

Run with `uv run pytest -q -m engine tests/explainer-videos/test_ev_engine_e2e.py`. The engine is installed once per run into a
temporary install folder; its packages are seeded from music-video's installed engine when the pins match."""
import json
import os
import subprocess
import sys

import pytest
from PIL import Image

from ev_fixtures import ENTRY, REAL_MV_INSTALL
from explainer import build, timeline
from test_ev_timeline import put_take, script_of, video

pytestmark = pytest.mark.engine


@pytest.fixture(scope="module")
def installed(tmp_path_factory):
    root = tmp_path_factory.mktemp("ev-engine")
    env = {**os.environ, "EV_INSTALL_DIR": str(root), "MV_INSTALL_DIR": str(REAL_MV_INSTALL),
           "EV_SETTINGS": str(root / "settings.json")}
    env.pop("EXPLAINER_VIDEOS_HOME", None)
    r = subprocess.run([sys.executable, str(ENTRY), "doctor", "--no-keys"], env=env, capture_output=True,
                       text=True, encoding="utf-8")
    assert r.returncode == 0, r.stdout + r.stderr
    return root


@pytest.fixture
def engine_env(installed, monkeypatch):
    monkeypatch.setenv("EV_INSTALL_DIR", str(installed))
    monkeypatch.setenv("MV_INSTALL_DIR", str(REAL_MV_INSTALL))


def _take(v, paras, ev_mp3, lang=None):
    mp3 = put_take(v, 1, paras, lang=lang)
    mp3.write_bytes(ev_mp3(2.0))  # a real 2-second take: the timeline measures it


def _pixel(png, xy=(960, 540)):
    with Image.open(png) as im:
        return im.convert("RGB").getpixel(xy)


SCENE = """import React from 'react';
import {AbsoluteFill} from 'remotion';
import {Scene, Say, cue, t} from '@ev/kit';

const ID = 1;

export const S01: React.FC = () => (
  <Scene id={ID} fadeIn={0}>
    <AbsoluteFill style={{background: t({en: '#ff0000', 'pt-BR': '#00ff00'})}} />
    <Say x={100} y={400} from={cue(ID, 'blue')} to={9999} size={90}>{t({en: 'Blue', 'pt-BR': 'Azul'})}</Say>
  </Scene>
);
"""


def test_new_video_typechecks_and_renders_still_at_cue(ev_ws, engine_env, ev_mp3):
    v = video(ev_ws, script_of(("Blue", ["The sky is blue."])))
    _take(v, ["The sky is blue."], ev_mp3)
    timeline.build(v, None)
    assert build.typecheck(v) == 0  # the template as `new` wrote it
    (v.dir / "scenes" / "S01.tsx").write_text(SCENE, encoding="utf-8")
    assert build.typecheck(v) == 0
    out = build.stills(v, 1, None, cues=True, every=None)
    pngs = sorted(out.glob("s01-*.png"))
    stills = [p for p in pngs if "sheet" not in p.name]
    assert stills and any("sheet" in p.name for p in pngs), list(out.iterdir())
    assert _pixel(stills[0]) == pytest.approx((255, 0, 0), abs=8)
    frame = int(stills[0].stem.split("-")[1])
    tl = json.loads(v.timeline_path(None).read_text(encoding="utf-8"))
    blue = next(w for w in tl["scenes"][0]["words"] if w["w"].startswith("blue"))
    assert frame >= blue["f"]  # the still is taken just after the cue phrase starts


def test_two_language_still(ev_ws, engine_env, ev_mp3):
    v = video(ev_ws, script_of(("Blue", ["The sky is blue."])), languages=("en", "pt-BR"))
    v.script_path("pt-BR").write_text(script_of(("Azul", ["O céu é azul."])), encoding="utf-8")
    _take(v, ["The sky is blue."], ev_mp3)
    _take(v, ["O céu é azul."], ev_mp3, lang="pt-BR")
    timeline.build(v, None)
    timeline.build(v, "pt-BR")
    (v.dir / "cues.pt-BR.json").write_text(json.dumps({"1": {"blue": "azul"}}), encoding="utf-8")
    (v.dir / "scenes" / "S01.tsx").write_text(SCENE, encoding="utf-8")
    out = build.stills(v, 1, "pt-BR", cues=True, every=None)
    stills = sorted(p for p in out.glob("s01-*.png") if "sheet" not in p.name)
    assert stills and out.name == "pt-BR"
    assert _pixel(stills[0]) == pytest.approx((0, 255, 0), abs=8)  # t() gave the pt-BR value
    tl = json.loads(v.timeline_path("pt-BR").read_text(encoding="utf-8"))
    azul = next(w for w in tl["scenes"][0]["words"] if w["w"].startswith("azul"))
    assert int(stills[0].stem.split("-")[1]) >= azul["f"]  # the cue went through cues.pt-BR.json


def test_same_slug_in_another_project_builds_its_own_scenes(ev_ws, engine_env, ev_mp3, tmp_path):
    # The engine reaches a video through .entries/<slug>/video; a video of the same name in another project folder
    # must not be drawn from the bundler's cache of the first one.
    from explainer.workspace import init_workspace
    other = init_workspace(tmp_path / "other" / "Explainers", tmp_path / "other" / "Finals")
    for ws, colour in ((ev_ws, "#ff0000"), (other, "#0000ff")):
        v = video(ws, script_of(("Blue", ["The sky is blue."])))
        _take(v, ["The sky is blue."], ev_mp3)
        timeline.build(v, None)
        (v.dir / "scenes" / "S01.tsx").write_text(SCENE.replace("'#ff0000'", repr(colour)), encoding="utf-8")
        out = build.stills(v, 1, None, cues=False, every=None, frames=[5])
        assert _pixel(out / "s01-0005.png") == pytest.approx(tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5)), abs=8)

FONT_SCENE = """import React from 'react';
import {Scene, Say, Spoken, sceneDur} from '@ev/kit';

const ID = 1;

export const S01: React.FC = () => (
  <Scene id={ID} fadeIn={0}>
    <Spoken id={ID} from={0} to={sceneDur(ID)} x={100} y={200} w={1700} size={110} font={FONT} />
    <Say x={100} y={700} from={0} to={sceneDur(ID)} size={110} font={FONT}>The sky is blue.</Say>
  </Scene>
);
"""


def test_spoken_and_say_take_a_font(ev_ws, engine_env, ev_mp3):
    # A typed page or a handwritten note needs its own typeface; the theme has one serif and one mono for the film.
    v = video(ev_ws, script_of(("Blue", ["The sky is blue."])))
    _take(v, ["The sky is blue."], ev_mp3)
    timeline.build(v, None)
    shots = []
    for font in ('"Courier New", monospace', 'Georgia, serif'):
        (v.dir / "scenes" / "S01.tsx").write_text(FONT_SCENE.replace("{FONT}", "{" + json.dumps(font) + "}"),
                                                  encoding="utf-8")
        assert build.typecheck(v) == 0
        out = build.stills(v, 1, None, cues=False, every=None, frames=[50])
        with Image.open(out / "s01-0050.png") as im:
            shots.append(im.convert("L").tobytes())
    assert shots[0] != shots[1]
