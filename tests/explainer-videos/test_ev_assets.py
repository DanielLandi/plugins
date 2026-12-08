import base64
import importlib.util
import json
import os
import re
import sys
import types

import pytest
import yaml

from explainer import art, blender, commons, http, music
from explainer.errors import EVError
from explainer.video import load_video, new_video

PNG = b"\x89PNG\r\n\x1a\nfake-image"
MP3 = b"ID3fake-audio"


def make(ev_ws, cap=5.0, plan=None):
    v = new_video(ev_ws, "sky", "Sky")
    cfg = yaml.safe_load((v.dir / "video.yaml").read_text(encoding="utf-8"))
    cfg["cap"] = cap
    (v.dir / "video.yaml").write_text(yaml.safe_dump(cfg), encoding="utf-8")
    if plan is not None:
        (v.dir / "plan.md").write_text(plan, encoding="utf-8")
    return load_video(ev_ws, "sky")


def rows(v):
    f = v.dir / "spend.md"
    return [l for l in f.read_text(encoding="utf-8").splitlines() if l.startswith("| 2")] if f.is_file() else []


@pytest.fixture
def fake_gemini(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "gm-test-key-0123456789")
    calls = []
    state = {"fail": False, "empty": False}

    def transport(method, url, headers, body, timeout):
        calls.append((method, url, headers, json.loads(body)))
        if state["fail"]:
            raise OSError("network down")
        if state["empty"]:
            return 200, b'{"steps": []}'
        if json.loads(body)["model"].startswith("lyria"):
            block = {"type": "audio", "data": base64.b64encode(MP3).decode()}
        else:
            block = {"type": "image", "data": base64.b64encode(PNG).decode()}
        return 200, json.dumps({"steps": [{"content": [{"type": "text", "text": "ok"}, block]}]}).encode()

    http.set_transport(transport)
    yield calls, state
    http.set_transport(None)


def test_art_writes_take_logs_spend_and_credit(ev_ws, fake_gemini):
    calls, _ = fake_gemini
    v = make(ev_ws)
    out = art.make(v, "moon", "a full moon", "flat paper cut-out", None)
    assert out == v.source / "generated" / "moon.take-1.png" and out.read_bytes() == PNG
    method, url, headers, body = calls[0]
    assert url == "https://generativelanguage.googleapis.com/v1beta/interactions"
    assert headers["Api-Revision"] == "2026-05-20" and headers["x-goog-api-key"] == "gm-test-key-0123456789"
    assert body["model"] == "gemini-3.1-flash-image"
    assert body["input"] == "a full moon flat paper cut-out"
    assert body["response_format"] == {"type": "image", "aspect_ratio": "16:9", "image_size": "1K"}
    assert [r.split("|")[-2].strip() for r in rows(v)] == ["done"]
    assert "$0.07" in rows(v)[0]
    credits = json.loads((v.source / "credits.json").read_text(encoding="utf-8"))
    assert credits == [{"file": "generated/moon.take-1.png", "title": "moon", "author": "Gemini 3.1 Flash Image",
                        "licence": "generated", "source_url": "", "kind": "generated"}]
    assert art.make(v, "moon", "a full moon", None, None).name == "moon.take-2.png"
    assert len(json.loads((v.source / "credits.json").read_text(encoding="utf-8"))) == 2


def test_art_refuses_over_cap(ev_ws, fake_gemini):
    calls, _ = fake_gemini
    v = make(ev_ws, cap=0.07)
    art.make(v, "moon", "a moon", None, None)
    with pytest.raises(EVError, match="cap"):
        art.make(v, "moon", "a moon", None, None)
    with pytest.raises(EVError, match="cap"):
        art.make(v, "moon", "a moon", None, 0)
    assert len(calls) == 1


def test_art_failure_is_marked_failed_and_empty_answer_too(ev_ws, fake_gemini):
    _, state = fake_gemini
    v = make(ev_ws)
    state["fail"] = True
    with pytest.raises(EVError):
        art.make(v, "moon", "a moon", None, None)
    state["fail"], state["empty"] = False, True
    with pytest.raises(EVError, match="without an image"):
        art.make(v, "moon", "a moon", None, None)
    assert [r.split("|")[-2].strip() for r in rows(v)] == ["failed", "failed"]
    assert not list((v.source / "generated").glob("*.png"))


def test_pictures_section_of_plan(ev_ws):
    plan = ("# Plan\n\n## Scenes\n- x: not a picture\n\n## Pictures\nstyle: soft chalk\n- moon: a full moon: pale\n"
            "- star: one star\n\n## Cost\n- y: no\n")
    v = make(ev_ws, plan=plan)
    pics, style = art.pictures(v)
    assert pics == {"moon": "a full moon: pale", "star": "one star"} and style == "soft chalk"
    with pytest.raises(EVError, match="no picture 'sun'"):
        art.prompt_for(v, "sun")
    assert art.prompt_for(v, "star") == ("one star", "soft chalk")


def test_template_plan_shows_pictures_section(ev_ws):
    v = make(ev_ws)
    assert "## Pictures" in (v.dir / "plan.md").read_text(encoding="utf-8")
    assert art.pictures(v)[0] == {}


def test_music_writes_bed_and_prompt(ev_ws, fake_gemini):
    calls, _ = fake_gemini
    v = make(ev_ws)
    out = music.make(v, 1, "slow warm pad, no drums", None)
    assert out == v.source / "music" / "bed-1.mp3" and out.read_bytes() == MP3
    assert out.with_suffix(".txt").read_text(encoding="utf-8").strip() == "slow warm pad, no drums"
    assert calls[0][3] == {"model": "lyria-3.5", "input": "slow warm pad, no drums", "response_format": {"type": "audio"}}
    assert "$0.08" in rows(v)[0]
    with pytest.raises(EVError, match="exists"):
        music.make(v, 1, "again", None)
    assert len(calls) == 1


def test_music_refuses_over_cap(ev_ws, fake_gemini):
    calls, _ = fake_gemini
    with pytest.raises(EVError, match="cap"):
        music.make(make(ev_ws, cap=0.05), 1, "pad", None)
    assert calls == []


class FakeCommons:
    def __init__(self, licence="Public domain", author="<b>Someone</b>"):
        self.licence, self.author, self.calls = licence, author, []

    def __call__(self, method, url, headers, body, timeout):
        self.calls.append((url, headers))
        if "upload.example" in url:
            return 200, PNG
        if "generator=search" in url:
            def hit(title, index, licence):
                return {"title": title, "index": index,
                        "imageinfo": [{"extmetadata": {"LicenseShortName": {"value": licence}}}]}
            pages = {"7": hit("File:Sun.jpg", 2, "CC BY-SA 4.0"), "3": hit("File:Moon.jpg", 1, self.licence),
                     "9": {"title": "File:Bare.jpg", "index": 3}}
            return 200, json.dumps({"query": {"pages": pages}}).encode()
        page = {"title": "File:Moon.jpg", "imageinfo": [{
            "url": "https://upload.example/Moon.jpg", "thumburl": "https://upload.example/Moon-2400.jpg",
            "descriptionurl": "https://commons.wikimedia.org/wiki/File:Moon.jpg", "width": 3000, "height": 2000,
            "extmetadata": {"LicenseShortName": {"value": self.licence}, "Artist": {"value": self.author}}}]}
        return 200, json.dumps({"query": {"pages": {"1": page}}}).encode()


@pytest.fixture
def fake_commons(monkeypatch):
    monkeypatch.setattr(commons.time, "sleep", lambda s: None)
    fc = FakeCommons()
    http.set_transport(fc)
    yield fc
    http.set_transport(None)


def test_commons_search(fake_commons):
    # Each hit carries its licence and whether `get` will take it, in Commons' own order, so a plan can name files
    # it can actually download.
    assert commons.search("moon") == [
        {"title": "File:Moon.jpg", "licence": "Public domain", "free": True},
        {"title": "File:Sun.jpg", "licence": "CC BY-SA 4.0", "free": False},
        {"title": "File:Bare.jpg", "licence": "", "free": False}]
    ua = fake_commons.calls[0][1]["User-Agent"]
    assert "github.com/DanielLandi/plugins" in ua and "@" not in ua


def test_commons_search_cli_shows_licences(fake_commons, capsys):
    from explainer import cli
    assert cli.main(["commons", "search", "moon"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "ok  File:Moon.jpg  (Public domain)", "no  File:Sun.jpg  (CC BY-SA 4.0)", "no  File:Bare.jpg  (licence unknown)"]


@pytest.mark.parametrize("licence", ["CC BY-SA 4.0", "CC BY 2.0", "GFDL"])
def test_commons_refuses_cc_by_sa(ev_ws, fake_commons, licence):
    fake_commons.licence = licence
    v = make(ev_ws)
    with pytest.raises(EVError, match="licence"):
        commons.get(v, "File:Moon.jpg")
    assert not list((v.source / "images").glob("*")) and not (v.source / "credits.json").exists()


@pytest.mark.parametrize("licence", ["Public domain", "CC0", "CC0 1.0", "PD-old-70"])
def test_commons_accepts_public_domain(ev_ws, fake_commons, licence):
    fake_commons.licence = licence
    assert commons.get(make(ev_ws), "File:Moon.jpg").read_bytes() == PNG


def test_commons_writes_credit(ev_ws, fake_commons):
    v = make(ev_ws)
    out = commons.get(v, "File:Moon.jpg")
    assert out == v.source / "images" / "Moon.jpg" and out.read_bytes() == PNG
    assert commons.get(v, "Moon.jpg") == out  # the File: prefix is optional, nothing is duplicated
    credits = json.loads((v.source / "credits.json").read_text(encoding="utf-8"))
    assert credits == [{"file": "images/Moon.jpg", "title": "Moon.jpg", "author": "Someone", "licence": "Public domain",
                        "source_url": "https://commons.wikimedia.org/wiki/File:Moon.jpg", "kind": "commons"}]


def test_commons_missing_file(ev_ws, monkeypatch):
    monkeypatch.setattr(commons.time, "sleep", lambda s: None)
    http.set_transport(lambda *a: (200, json.dumps({"query": {"pages": {"-1": {"title": "File:No", "missing": ""}}}}).encode()))
    try:
        with pytest.raises(EVError, match="no file"):
            commons.get(make(ev_ws), "File:No")
    finally:
        http.set_transport(None)


def test_blender_command_line(ev_ws, monkeypatch):
    v = make(ev_ws)
    v.cfg["languages"] = ["en", "pt-BR"]
    (v.dir / "blender").mkdir(exist_ok=True)
    (v.dir / "blender" / "orbit.py").write_text("pass\n", encoding="utf-8")
    seen = {}

    def runner(cmd, env=None, **kw):
        seen.update(cmd=cmd, env=env, kw=kw)
        return types.SimpleNamespace(returncode=0)

    monkeypatch.setattr(blender, "find_blender", lambda: "/opt/blender")
    monkeypatch.setattr(blender, "_run", runner)
    assert blender.run(v, "orbit", "render", "pt-BR") == 0
    cmd = seen["cmd"]
    # Blender ignores PYTHONPATH: a --python-expr puts the helpers on sys.path before the script runs.
    assert cmd[:4] == ["/opt/blender", "-b", "--python-exit-code", "1"]
    assert cmd[4] == "--python-expr" and cmd[6:] == ["-P", str(v.dir / "blender" / "orbit.py"), "--", "render"]
    env = seen["env"]
    assert env["EV_VIDEO"] == str(v.dir) and env["EV_SOURCE"] == str(v.source) and env["EV_LANG"] == "pt-BR"
    assert json.loads(env["EV_BLENDER_PATH"]) == [str(blender.ENGINE_BLENDER), str(v.dir / "blender")]
    assert "sys.path.extend" in cmd[5]  # after the standard library and Blender's own modules, never ahead of them
    assert blender.run(v, "orbit.py", "still", None) == 0
    assert seen["cmd"][-1] == "still" and seen["env"]["EV_LANG"] == "en"
    with pytest.raises(EVError, match="no script"):
        blender.run(v, "nope", "still", None)
    with pytest.raises(EVError, match="still or render"):
        blender.run(v, "orbit", "movie", None)


def test_blender_frame_for_a_still(ev_ws, monkeypatch):
    v = make(ev_ws)
    (v.dir / "blender").mkdir(exist_ok=True)
    (v.dir / "blender" / "orbit.py").write_text("pass\n", encoding="utf-8")
    seen = {}
    monkeypatch.setattr(blender, "find_blender", lambda: "/opt/blender")
    monkeypatch.setattr(blender, "_run", lambda cmd, env=None, **kw: seen.update(cmd=cmd) or types.SimpleNamespace(returncode=0))
    assert blender.run(v, "orbit", "still", None, frame=120) == 0
    assert seen["cmd"][-3:] == ["--", "still", "120"]
    with pytest.raises(EVError, match="still"):
        blender.run(v, "orbit", "render", None, frame=120)
    with pytest.raises(EVError, match="0 or more"):
        blender.run(v, "orbit", "still", None, frame=-5)


def _real_blender():
    try:
        return blender.find_blender()
    except EVError:
        return None


@pytest.mark.skipif(_real_blender() is None, reason="Blender is not installed")
def test_real_blender_finds_the_helpers_and_the_videos_own_modules(ev_ws):
    """Blender's own Python, run as the command runs it: the engine's common and cuelib import, and so does a
    helper module kept next to the script in the video's blender/ folder."""
    v = make(ev_ws)
    folder = v.dir / "blender"
    folder.mkdir(exist_ok=True)
    (folder / "shapes.py").write_text("ANSWER = 42\n", encoding="utf-8")
    (folder / "probe.py").write_text(
        "import common, cuelib, shapes\n"
        "assert hasattr(common, 'main') and hasattr(cuelib, 'Narration') and shapes.ANSWER == 42\n",
        encoding="utf-8")
    assert blender.run(v, "probe", "still", None) == 0


@pytest.mark.skipif(_real_blender() is None, reason="Blender is not installed")
def test_real_blender_a_video_module_never_shadows_the_standard_library(ev_ws):
    """A module in the video's blender/ folder named like a standard one that Blender has not loaded yet
    (statistics) is found after the standard library, never instead of it."""
    v = make(ev_ws)
    folder = v.dir / "blender"
    folder.mkdir(exist_ok=True)
    (folder / "statistics.py").write_text("raise ImportError('the decoy was imported')\n", encoding="utf-8")
    (folder / "probe.py").write_text("import common, statistics\nassert statistics.mean([1, 3]) == 2\n", encoding="utf-8")
    assert blender.run(v, "probe", "still", None) == 0


@pytest.mark.skipif(_real_blender() is None, reason="Blender is not installed")
@pytest.mark.parametrize("body", ["raise RuntimeError('the scene failed')\n", "import no_such_module_here\n"])
def test_real_blender_a_failing_script_exits_non_zero(ev_ws, body):
    v = make(ev_ws)
    folder = v.dir / "blender"
    folder.mkdir(exist_ok=True)
    (folder / "broken.py").write_text(body, encoding="utf-8")
    assert blender.run(v, "broken", "still", None) != 0


def test_blender_missing_is_explained(ev_ws, monkeypatch):
    monkeypatch.setattr(blender.shutil, "which", lambda n: None)
    monkeypatch.setattr(blender, "MAC_APP", blender.Path("/nonexistent/Blender"))
    with pytest.raises(EVError, match="blender.org"):
        blender.find_blender()


@pytest.fixture
def common(monkeypatch):
    """engine/blender/common.py imported with a fake bpy (Blender's Python is not here)."""
    frames_made = []
    scene = types.SimpleNamespace(
        frame_start=0, frame_end=0, frame_set=lambda f: None,
        render=types.SimpleNamespace(resolution_x=1920, resolution_y=1080, resolution_percentage=100, filepath=""))

    def render(write_still=False):
        path = scene.render.filepath
        import os
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "wb").write(b"png")
        frames_made.append(path)

    bpy = types.ModuleType("bpy")
    bpy.context = types.SimpleNamespace(scene=scene)
    bpy.ops = types.SimpleNamespace(render=types.SimpleNamespace(render=render))
    monkeypatch.setitem(sys.modules, "bpy", bpy)
    from explainer.blender import ENGINE_BLENDER
    spec = importlib.util.spec_from_file_location("ev_blender_common", ENGINE_BLENDER / "common.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.frames_made = frames_made
    mod.encoded = []

    def encode(pattern, out):
        mod.encoded.append((pattern, out))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        open(out, "wb").write(b"mp4")

    monkeypatch.setattr(mod, "_encode", encode)
    return mod


def _env(monkeypatch, tmp_path, lang=None):
    monkeypatch.setenv("EV_PRIMARY", "en")
    video, source = tmp_path / "video", tmp_path / "res" / "_source"
    video.mkdir(); source.mkdir(parents=True)
    monkeypatch.setenv("EV_VIDEO", str(video))
    monkeypatch.setenv("EV_SOURCE", str(source))
    monkeypatch.setenv("EV_WORK", str(tmp_path / "work"))
    if lang:
        monkeypatch.setenv("EV_LANG", lang)
    else:
        monkeypatch.delenv("EV_LANG", raising=False)
    return video, source


def test_common_writes_clips_json_atomically(common, monkeypatch, tmp_path):
    video, source = _env(monkeypatch, tmp_path)
    (video / "clips.json").write_text(json.dumps({"other": {"frames": 5, "w": 10, "h": 10}}), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["blender", "--", "render"])
    called = []
    common.main("orbit", 4, lambda f: called.append(f))
    assert called == [0, 1, 2, 3] and len(common.frames_made) == 4
    assert common.encoded[0][1] == str(source / "clips" / "orbit.mp4")
    assert str(tmp_path / "work") in common.frames_made[0]  # renders to the work folder, not the project
    assert json.loads((video / "clips.json").read_text(encoding="utf-8")) == {
        "other": {"frames": 5, "w": 10, "h": 10}, "orbit": {"frames": 4, "w": 1920, "h": 1080}}
    assert not list(video.glob("*.tmp"))


def test_common_language_variant_and_still(common, monkeypatch, tmp_path):
    video, source = _env(monkeypatch, tmp_path, lang="pt-BR")
    monkeypatch.setattr(sys, "argv", ["blender", "--", "render"])
    common.main("orbit", 2, lambda f: None)
    assert common.encoded[0][1] == str(source / "clips" / "orbit-pt-BR.mp4")
    assert "orbit-pt-BR" in json.loads((video / "clips.json").read_text(encoding="utf-8"))
    monkeypatch.setattr(sys, "argv", ["blender", "--", "still"])
    common.encoded.clear()
    common.main("orbit", 2, lambda f: None)
    assert common.encoded == [] and common.frames_made[-1].endswith(".png") and "still" in common.frames_made[-1]


@pytest.mark.parametrize("frame", ["2", "-1"])
def test_common_still_refuses_a_frame_outside_the_clip(common, monkeypatch, tmp_path, frame):
    _env(monkeypatch, tmp_path)
    monkeypatch.setattr(sys, "argv", ["blender", "--", "still", frame])
    with pytest.raises(SystemExit, match="0 to 1"):
        common.main("orbit", 2, lambda f: None)
    assert common.frames_made == []


@pytest.mark.parametrize("what", ["art", "music"])
def test_missing_key_writes_no_spend_row(ev_ws, what):
    calls = []
    http.set_transport(lambda *a: calls.append(a) or (200, b"{}"))
    try:
        v = make(ev_ws)
        with pytest.raises(EVError, match="key"):
            art.make(v, "moon", "a moon", None, None) if what == "art" else music.make(v, 1, "pad", None)
    finally:
        http.set_transport(None)
    assert calls == [] and rows(v) == []


def test_image_found_in_any_nesting(ev_ws, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "gm-test-key-0123456789")
    reply = {"outputs": [{"parts": [{"type": "text", "text": "hi"}, {"nested": {"type": "image", "data": base64.b64encode(PNG).decode()}}]}]}
    http.set_transport(lambda *a: (200, json.dumps(reply).encode()))
    try:
        assert art.make(make(ev_ws), "moon", "a moon", None, None).read_bytes() == PNG
    finally:
        http.set_transport(None)


def _race(*jobs):
    """Run the jobs in parallel threads; returns (results, errors)."""
    import threading
    got, errors = [], []

    def run(job):
        try:
            got.append(job())
        except Exception as e:  # noqa: BLE001 - the test inspects it
            errors.append(e)
    threads = [threading.Thread(target=run, args=(j,)) for j in jobs]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    return got, errors


def test_two_parallel_art_takes_get_different_numbers(ev_ws, fake_gemini):
    import threading
    v = make(ev_ws)
    both_in_flight = threading.Barrier(2, timeout=10)
    real = http._transport

    def transport(*a):
        both_in_flight.wait()  # both calls are paid before either writes its file
        return real(*a)
    http.set_transport(transport)
    got, errors = _race(lambda: art.make(v, "moon", "a moon", None, None), lambda: art.make(v, "moon", "a moon", None, None))
    assert errors == []
    assert sorted(p.name for p in got) == ["moon.take-1.png", "moon.take-2.png"]
    assert sorted(r.split("|")[3].strip() for r in rows(v)) == ["moon take 1", "moon take 2"]
    assert not list((v.source / "generated").glob("*.part"))


def test_two_parallel_music_beds_for_the_same_slot_pay_once(ev_ws, fake_gemini):
    import time
    calls, _ = fake_gemini
    v = make(ev_ws)
    real = http._transport

    def transport(*a):
        time.sleep(0.5)
        return real(*a)
    http.set_transport(transport)
    got, errors = _race(lambda: music.make(v, 1, "pad", None), lambda: music.make(v, 1, "pad", None))
    assert len(got) == 1 and len(errors) == 1 and isinstance(errors[0], EVError)
    assert re.search("exists|another command is making", str(errors[0]))
    assert len(calls) == 1 and len(rows(v)) == 1
    assert not list((v.source / "music").glob("*.part"))


@pytest.mark.parametrize("licence,free", [("Not public domain", False), ("Public domain in the US only", True),
                                          ("public domain", True), ("PD-US", True), ("CC0", True),
                                          ("CC BY-SA 4.0 (public domain parts)", False)])
def test_commons_free_licences_are_matched_from_the_start(licence, free):
    assert commons.is_free(licence) is free


def test_commons_a_drawing_is_saved_under_its_thumbnails_format(ev_ws, fake_commons):
    # An SVG's thumburl is a PNG: the saved file is named .png, never "Map.svg" holding PNG bytes.
    real = fake_commons.__call__

    def svg(method, url, headers, body, timeout):
        status, data = real(method, url, headers, body, timeout)
        if b'"pages"' in data and b"Moon.jpg" in data and b"generator" not in url.encode():
            data = (data.replace(b"File:Moon.jpg", b"File:Map of the sky.svg").replace(b"Moon-2400.jpg", b"Map-2400.svg.png")
                    .replace(b"upload.example/Moon.jpg", b"upload.example/Map.svg"))
        return status, data
    http.set_transport(svg)
    v = make(ev_ws)
    out = commons.get(v, "File:Map of the sky.svg")
    assert out.name == "Map_of_the_sky.png" and out.read_bytes() == PNG
    assert json.loads((v.source / "credits.json").read_text(encoding="utf-8"))[0]["file"] == "images/Map_of_the_sky.png"


def test_blender_refuses_a_language_the_video_does_not_have(ev_ws, monkeypatch):
    v = make(ev_ws)
    (v.dir / "blender").mkdir(exist_ok=True)
    (v.dir / "blender" / "orbit.py").write_text("pass\n", encoding="utf-8")
    monkeypatch.setattr(blender, "find_blender", lambda: "/opt/blender")
    monkeypatch.setattr(blender, "_run", lambda *a, **k: pytest.fail("ran Blender"))
    with pytest.raises(EVError, match="'fr' is not one of this video's languages"):
        blender.run(v, "orbit", "render", "fr")


def test_common_records_the_size_the_clip_is_rendered_at(common, monkeypatch, tmp_path):
    video, _source = _env(monkeypatch, tmp_path)
    sys.modules["bpy"].context.scene.render.resolution_percentage = 50
    monkeypatch.setattr(sys, "argv", ["blender", "--", "render"])
    common.main("orbit", 2, lambda f: None)
    assert json.loads((video / "clips.json").read_text(encoding="utf-8"))["orbit"] == {"frames": 2, "w": 960, "h": 540}


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX file modes")
def test_common_clips_json_keeps_a_normal_mode_and_no_temp_on_failure(common, monkeypatch, tmp_path):
    video, _source = _env(monkeypatch, tmp_path)
    common.write_clip_entry("a", 2, 10, 10)
    assert (video / "clips.json").stat().st_mode & 0o777 == 0o666 & ~_umask()
    monkeypatch.setattr(common.json, "dump", lambda *a, **k: (_ for _ in ()).throw(OSError("disk full")))
    with pytest.raises(OSError):
        common.write_clip_entry("b", 2, 10, 10)
    assert sorted(p.name for p in video.iterdir()) == ["clips.json", "clips.json.lock"] or \
        sorted(p.name for p in video.iterdir()) == ["clips.json"]


def _umask():
    old = os.umask(0)
    os.umask(old)
    return old


def test_common_two_clips_written_at_once_both_stay(common, monkeypatch, tmp_path):
    import threading
    import time as _time
    video, _source = _env(monkeypatch, tmp_path)
    real_load = common.json.load

    def slow_load(fh):  # widen the window between reading clips.json and replacing it
        data = real_load(fh)
        _time.sleep(0.3)
        return data
    (video / "clips.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(common.json, "load", slow_load)
    threads = [threading.Thread(target=common.write_clip_entry, args=(name, 2, 10, 10)) for name in ("a", "b")]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(json.loads((video / "clips.json").read_text(encoding="utf-8"))) == ["a", "b"]


@pytest.mark.skipif(_real_blender() is None, reason="Blender is not installed")
def test_real_blender_an_error_in_the_boot_line_exits_non_zero(ev_ws, monkeypatch):
    v = make(ev_ws)
    folder = v.dir / "blender"
    folder.mkdir(exist_ok=True)
    (folder / "fine.py").write_text("pass\n", encoding="utf-8")
    monkeypatch.setattr(blender, "BOOT", "raise RuntimeError('the boot line failed')")
    assert blender.run(v, "fine", "still", None) != 0


@pytest.mark.skipif(_real_blender() is None, reason="Blender is not installed")
def test_real_blender_a_refusal_from_the_helpers_exits_non_zero(ev_ws):
    # common.main refuses a frame outside the clip with SystemExit("..."): Blender must not end that with 0.
    v = make(ev_ws)
    folder = v.dir / "blender"
    folder.mkdir(exist_ok=True)
    (folder / "short.py").write_text("from common import main\nmain('short', 2, lambda f: None)\n", encoding="utf-8")
    assert blender.run(v, "short", "still", None, frame=5) != 0
