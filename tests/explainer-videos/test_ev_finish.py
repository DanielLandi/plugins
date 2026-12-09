import json

import pytest

from explainer import films, finish
from explainer.errors import EVError
from test_ev_timeline import script_of, video

FPS = 30


def tl(paras_by_scene, total):
    """A timeline whose scenes start at the given frames; paras are (audioFrom, audioFrames) in the scene."""
    scenes = []
    for start, paras in paras_by_scene:
        scenes.append({"id": len(scenes) + 1, "start": start,
                       "paras": [{"audioFrom": a, "audioFrames": n, "end": a + n} for a, n in paras]})
    return {"fps": FPS, "total": total, "scenes": scenes}


def test_voice_gaps_from_timeline():
    # speech 1-3 s and 10-12 s (scene 1, 0 s) and 20-22 s (scene 2 starts at 15 s): the head is 1 s (too short to
    # swell), the gaps 3-10 s and 12-20 s count, and the tail 22-30 s counts.
    t = tl([(0, [(30, 60), (300, 60)]), (450, [(150, 60)])], 30 * FPS)
    assert finish.voice_gaps(t) == [(3.0, 10.0), (12.0, 20.0), (22.0, 30.0)]


def test_voice_gaps_ignore_pauses_shorter_than_the_minimum():
    t = tl([(0, [(0, 30), (60, 30)])], 5 * FPS)  # speech 0-1 s and 2-3 s: 1 s apart; the tail 3-5 s is 2 s
    assert finish.voice_gaps(t) == []


def test_swell_filter_shape():
    expr = finish.swell_filter([(3.0, 10.0), (22.0, 30.0)])
    assert expr.startswith("volume='pow(10,") and expr.endswith("eval=frame")
    assert "3.300" in expr and "9.700" in expr      # first gap: rise starts 0.3 s in, fall ends 0.3 s before the end
    assert "22.300" in expr and "29.700" in expr
    assert "12.0*" in expr                          # the swell's height in dB
    assert finish.swell_filter([]) == "volume='pow(10,12.0*(0)/20)':eval=frame"


def test_output_names_in_a_film_folder_and_in_the_flat_layout(ev_ws):
    v = video(ev_ws, script_of(("Blue", ["The sky is blue."])), languages=("en", "pt-BR"))
    p = films.Place(v, "pt-BR", v.results / "2026-12-08_pt-BR_Lucas")
    assert (p.film().name, p.music().name, p.music("next").name) == ("video.mp4", "video.music.mp4", "next.music.mp4")
    assert (p.captions(".srt").name, p.description.name, p.pinned.name) == ("captions.srt", "description.txt",
                                                                          "pinned-comment.txt")
    assert (p.thumb(0, "main").name, p.thumb(1, "x").name) == ("thumbnail.jpg", "thumbnail-b.jpg")
    assert p.preview(p.thumb(1, "x"), 320) == p.dir / "youtube" / "thumbnail-b.320.jpg"
    f = films.flat_place(v, "pt-BR")
    assert f.music().name == "sky.pt-BR.music.mp4" and f.music("sky.next").name == "sky.next.pt-BR.music.mp4"
    assert f.music().parent == v.results and f.pinned == v.results / "youtube" / "pinned.pt-BR.txt"
    assert f.thumb(0, "main") == v.results / "youtube" / "thumb-main.pt-BR.jpg"
    assert films.flat_place(v, "en").film() == v.results / "sky.mp4"


def test_render_refuses_without_timeline(ev_ws):
    v = video(ev_ws, script_of(("Blue", ["The sky is blue."])))
    with pytest.raises(EVError, match=r"no timeline\.json yet: run `timeline sky`"):
        finish.render(v, "final", None, None)
    with pytest.raises(EVError, match="timeline"):
        finish.music(v, v.dir / "bed.mp3", None, None)


def test_audio_needs_an_earlier_final(ev_ws):
    v = video(ev_ws, script_of(("Blue", ["The sky is blue."])))
    (v.dir / "timeline.json").write_text(json.dumps(tl([(0, [(0, 30)])], 30)), encoding="utf-8")
    with pytest.raises(EVError, match="final"):
        finish.render(v, "audio", None, None)


def test_measure_parses_ebur128_summary(monkeypatch, tmp_path):
    summary = ("[Parsed_ebur128_0 @ 0x1] Summary:\n\n  Integrated loudness:\n    I:         -14.2 LUFS\n"
               "    Threshold: -24.2 LUFS\n\n  Loudness range:\n    LRA:         3.0 LU\n\n  True peak:\n"
               "    Peak:       -1.7 dBFS\n")
    class R:
        returncode, stderr = 0, summary
    monkeypatch.setattr(finish.subprocess, "run", lambda *a, **k: R)
    monkeypatch.setattr(finish.shutil, "which", lambda n: "/x/" + n)
    f = tmp_path / "a.mp4"
    f.write_bytes(b"x")
    assert finish.measure(f) == (-14.2, -1.7)


def test_measure_command_prints_length_too(monkeypatch, tmp_path, capsys):
    # The acceptance check compares a render's length with the one before it, so `measure` prints it.
    from explainer import cli
    summary = "Summary:\n  I:  -14.0 LUFS\n  Peak:  -1.7 dBFS\n"

    class R:
        returncode = 0

        def __init__(self, cmd):
            self.stdout = json.dumps({"format": {"duration": "125.504"}}) if "ffprobe" in cmd[0] else ""
            self.stderr = "" if "ffprobe" in cmd[0] else summary
    monkeypatch.setattr(finish.subprocess, "run", lambda cmd, **k: R(cmd))
    monkeypatch.setattr(finish.shutil, "which", lambda n: "/x/" + n)
    f = tmp_path / "a.mp4"
    f.write_bytes(b"x")
    assert cli.main(["measure", str(f)]) == 0
    assert capsys.readouterr().out.strip() == "2:05.50 (125.50 s), -14.0 LUFS, true peak -1.7 dBTP"

def _fake_engine(monkeypatch, returncode=0):
    """Replace the Remotion run: it writes its --out file (a partial one when it fails) and returns returncode."""
    from contextlib import contextmanager

    @contextmanager
    def fake(video, lang):
        yield video.work, None, {}
    monkeypatch.setattr(finish, "engine_session", fake)
    monkeypatch.setattr(finish.engine, "tool", lambda rt, name: ["tool"])

    def run_node(cmd, cwd, env):
        out = cmd[cmd.index("--out") + 1]
        open(out, "wb").write(b"raw")
        return returncode
    monkeypatch.setattr(finish.engine, "run_node", run_node)
    passes = []

    def loudnorm(src, dst, target):  # writes the film, as the real pass does
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(b"film")
        passes.append((src.name, dst.name))
    monkeypatch.setattr(finish, "loudnorm", loudnorm)
    return passes


def _ready(ev_ws):
    v = video(ev_ws, script_of(("Blue", ["The sky is blue."])))
    (v.dir / "timeline.json").write_text(json.dumps(tl([(0, [(0, 30)])], 30)), encoding="utf-8")
    return v


def test_audio_without_as_leaves_another_name_alone(ev_ws, monkeypatch):
    v = _ready(ev_ws)
    passes = _fake_engine(monkeypatch)
    finish.render(v, "final", None, "sky.next")
    with pytest.raises(EVError, match="final"):
        finish.render(v, "audio", None, None)  # video.mp4 has no render of its own
    assert [dst for _src, dst in passes] == ["sky.next.mp4"]
    finish.render(v, "audio", None, "sky.next")
    assert [dst for _src, dst in passes] == ["sky.next.mp4", "sky.next.mp4"]


def test_failed_render_leaves_no_raw(ev_ws, monkeypatch):
    v = _ready(ev_ws)
    passes = _fake_engine(monkeypatch, returncode=1)
    with pytest.raises(EVError, match="render failed"):
        finish.render(v, "final", None, None)
    assert not list(v.work.glob("*raw*")) and not passes
    with pytest.raises(EVError, match="final"):
        finish.render(v, "audio", None, None)


def _failing_ffmpeg(monkeypatch, fail=True):
    """ffmpeg that writes part of its output file (the last argument), then fails or finishes."""
    monkeypatch.setattr(finish.shutil, "which", lambda n: "/x/" + n)
    runs = []

    def run(cmd, what):
        runs.append(cmd[-1])
        open(cmd[-1], "wb").write(b"half a file")
        if fail:
            raise EVError(f"{what} failed: disk full")
    monkeypatch.setattr(finish, "_run", run)
    return runs


def test_a_failed_loudness_pass_leaves_the_film_byte_identical(tmp_path, monkeypatch):
    monkeypatch.setattr(finish, "_loudnorm_stats", lambda src, target: dict.fromkeys(
        ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset"), "0"))
    runs = _failing_ffmpeg(monkeypatch)
    film = tmp_path / "sky.mp4"
    film.write_bytes(b"the published film")
    with pytest.raises(EVError, match="disk full"):
        finish.loudnorm(tmp_path / "raw.mp4", film, -14.0)
    assert film.read_bytes() == b"the published film"
    assert runs == [str(tmp_path / "sky.part.mp4")] and sorted(p.name for p in tmp_path.iterdir()) == ["sky.mp4"]
    _failing_ffmpeg(monkeypatch, fail=False)
    finish.loudnorm(tmp_path / "raw.mp4", film, -14.0)
    assert film.read_bytes() == b"half a file" and sorted(p.name for p in tmp_path.iterdir()) == ["sky.mp4"]


def _music_ready(ev_ws, monkeypatch, tmp_path):
    v = _ready(ev_ws)
    monkeypatch.setattr(finish, "_duration", lambda f: 60.0)
    monkeypatch.setattr(finish, "_bed_start", lambda bed: 0.0)
    v.results.mkdir(parents=True, exist_ok=True)
    for name in ("sky.mp4", "sky.next.mp4"):
        (v.results / name).write_bytes(b"film")
    bed = tmp_path / "bed.mp3"
    bed.write_bytes(b"bed")
    return v, bed


def test_a_failed_music_mix_leaves_the_music_film_byte_identical(ev_ws, monkeypatch, tmp_path):
    v, bed = _music_ready(ev_ws, monkeypatch, tmp_path)
    old = v.results / "sky.next.music.mp4"
    old.write_bytes(b"the published music film")
    runs = _failing_ffmpeg(monkeypatch)
    with pytest.raises(EVError, match="disk full"):
        finish.music(v, bed, None, "sky.next")
    assert old.read_bytes() == b"the published music film"
    assert runs == [str(v.results / "sky.next.music.part.mp4")] and not list(v.results.glob("*.part.mp4"))


def test_music_over_a_published_music_film_needs_replace(ev_ws, monkeypatch, tmp_path):
    v, bed = _music_ready(ev_ws, monkeypatch, tmp_path)
    (v.results / "sky.music.mp4").write_bytes(b"published")
    runs = _failing_ffmpeg(monkeypatch, fail=False)
    with pytest.raises(EVError, match=r"sky\.music\.mp4.*rename.*--replace"):
        finish.music(v, bed, None, None)
    assert runs == [] and (v.results / "sky.music.mp4").read_bytes() == b"published"
    assert finish.music(v, bed, None, None, replace=True) == v.results / "sky.music.mp4"
    assert (v.results / "sky.music.mp4").read_bytes() == b"half a file"


def test_final_over_a_published_film_is_refused_without_as_or_replace(ev_ws, monkeypatch):
    v = _ready(ev_ws)
    passes = _fake_engine(monkeypatch)
    folder = films.new_place(v, "en").dir
    folder.mkdir(parents=True)
    (folder / "video.mp4").write_bytes(b"published")
    with pytest.raises(EVError, match=r"video\.mp4 is already published.*--as <new name>.*--replace"):
        finish.render(v, "final", None, None)
    assert passes == [] and not list(v.work.glob("*raw*"))  # refused before rendering
    (folder / "sky.next.mp4").write_bytes(b"an earlier try")
    finish.render(v, "final", None, "sky.next")  # --as may overwrite its own name
    finish.render(v, "final", None, None, replace=True)
    assert [dst for _src, dst in passes] == ["sky.next.mp4", "video.mp4"]
    with pytest.raises(EVError, match="--replace"):
        finish.render(v, "audio", None, None)
    finish.render(v, "audio", None, None, replace=True)
    finish.render(v, "rough", None, None)  # a rough cut is not published
    (v.results / "sky.rough.mp4").write_bytes(b"old rough")
    finish.render(v, "rough", None, None)
    assert [dst for _src, dst in passes][2:] == ["video.mp4", "sky.rough.mp4", "sky.rough.mp4"]


def test_render_command_passes_replace(ev_ws, monkeypatch, tmp_path):
    from explainer import cli
    monkeypatch.setenv("EXPLAINER_VIDEOS_HOME", str(ev_ws.root))
    _ready(ev_ws)
    seen = []
    monkeypatch.setattr(finish, "render", lambda v, what, lang, name, replace=False: seen.append(replace) or tmp_path / "x.mp4")
    monkeypatch.setattr(finish, "music", lambda v, bed, lang, name, replace=False: seen.append(replace) or tmp_path / "x.mp4")
    monkeypatch.setattr(finish, "sheets", lambda *a, **k: [])
    monkeypatch.setattr(finish, "measure", lambda f: (-14.0, -1.6))
    assert cli.main(["render", "sky", "final"]) == 0
    assert cli.main(["render", "sky", "final", "--replace"]) == 0
    assert cli.main(["render", "sky", "music", "bed.mp3", "--replace"]) == 0
    assert seen == [False, True, True]


def test_audio_and_music_refusals_point_to_the_rename_or_replace_not_as(ev_ws, monkeypatch, tmp_path):
    # `--as <new name>` cannot help here: audio redoes an earlier render of that name, music goes under <name>.mp4.
    v, bed = _music_ready(ev_ws, monkeypatch, tmp_path)
    _failing_ffmpeg(monkeypatch, fail=False)
    (v.results / "sky.music.mp4").write_bytes(b"published")
    with pytest.raises(EVError) as e:
        finish.music(v, bed, None, None)
    assert "--as" not in str(e.value) and "rename" in str(e.value) and "--replace" in str(e.value)
    _fake_engine(monkeypatch)
    v.work.mkdir(parents=True, exist_ok=True)
    (v.work / "final-raw.sky.mp4").write_bytes(b"raw")
    with pytest.raises(EVError) as e:
        finish.render(v, "audio", None, None)
    assert "--as" not in str(e.value) and "rename" in str(e.value) and "--replace" in str(e.value)


@pytest.mark.parametrize("kind,name,published", [
    ("final", "video", "video.mp4"),                   # --as the published name itself
    ("final", "video.music", "video.music.mp4"),       # lands on the published music film
    ("music", "sky.next", None),                       # its own name: allowed (no published file there)
])
def test_the_guard_compares_where_the_file_lands_not_whether_a_name_was_given(ev_ws, monkeypatch, tmp_path, kind,
                                                                              name, published):
    v = video(ev_ws, script_of(("Blue", ["The sky is blue."])), languages=("en", "pt-BR"))
    (v.dir / "timeline.json").write_text(json.dumps(tl([(0, [(0, 30)])], 30)), encoding="utf-8")
    monkeypatch.setattr(finish, "_duration", lambda f: 60.0)
    monkeypatch.setattr(finish, "_bed_start", lambda bed: 0.0)
    passes = _fake_engine(monkeypatch)
    _failing_ffmpeg(monkeypatch, fail=False)
    folder = films.new_place(v, "en").dir
    folder.mkdir(parents=True)
    for f in ("video.mp4", "video.music.mp4", "sky.next.mp4", "sky.next.music.mp4"):
        (folder / f).write_bytes(b"published")
    bed = tmp_path / "bed.mp3"
    bed.write_bytes(b"bed")
    go = (lambda **k: finish.render(v, "final", None, name, **k)) if kind == "final" else \
        (lambda **k: finish.music(v, bed, None, name, **k))
    if published is None:
        go()
        return
    with pytest.raises(EVError, match=rf"{published.replace('.', '[.]')} is already published"):
        go()
    assert passes == [] and (folder / published).read_bytes() == b"published"
    go(replace=True)


def test_a_film_open_elsewhere_gives_a_clear_error_not_a_permission_error(tmp_path, monkeypatch):
    # Windows: os.replace onto a film open in a player (or the notes page) raises PermissionError.
    monkeypatch.setattr(finish, "_loudnorm_stats", lambda src, target: dict.fromkeys(
        ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset"), "0"))
    _failing_ffmpeg(monkeypatch, fail=False)

    def locked(src, dst):
        raise PermissionError(13, "The file is in use by another process")
    monkeypatch.setattr(finish.os, "replace", locked)
    film = tmp_path / "sky.mp4"
    film.write_bytes(b"the published film")
    with pytest.raises(EVError, match=r"sky\.mp4.*open in another program.*close it"):
        finish.loudnorm(tmp_path / "raw.mp4", film, -14.0)
    assert film.read_bytes() == b"the published film" and not list(tmp_path.glob("*.part.mp4"))


def test_voice_gaps_merge_overlapping_speech():
    # Paragraph 1's audio runs 1-10 s and paragraph 2 (held earlier) 2-4 s: there is no gap at 4-12 s.
    t = {"fps": FPS, "total": 30 * FPS, "scenes": [{"id": 1, "start": 0, "paras": [
        {"audioFrom": 30, "audioFrames": 270, "end": 300}, {"audioFrom": 60, "audioFrames": 60, "end": 120},
        {"audioFrom": 360, "audioFrames": 240, "end": 600}]}]}
    assert finish.voice_gaps(t) == [(20.0, 30.0)]


def test_a_silent_film_is_named_not_a_loudnorm_error(tmp_path, monkeypatch):
    monkeypatch.setattr(finish, "_loudnorm_stats", lambda src, target: {
        "input_i": "-inf", "input_tp": "-inf", "input_lra": "0.00", "input_thresh": "-inf", "target_offset": "inf"})
    runs = _failing_ffmpeg(monkeypatch, fail=False)
    with pytest.raises(EVError, match=r"raw\.mp4 has no sound"):
        finish.loudnorm(tmp_path / "raw.mp4", tmp_path / "sky.mp4", -14.0)
    assert runs == []


def test_render_refuses_a_bed_for_anything_but_music(ev_ws, monkeypatch):
    from explainer import cli
    monkeypatch.setenv("EXPLAINER_VIDEOS_HOME", str(ev_ws.root))
    _ready(ev_ws)
    monkeypatch.setattr(finish, "render", lambda *a, **k: pytest.fail("rendered"))
    assert cli.main(["render", "sky", "final", "bed.mp3"]) == 2
