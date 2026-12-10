"""One folder per finished film: <results>/<slug>/<date>_<language>_<voice>[_<tag>]/ with the same file names inside
every time, how every command finds the newest one, the flat layout of 0.1.x still read, and `tidy`."""
import datetime as dt
import json
import os

import pytest
import yaml

from explainer import cli, films, finish, notes, youtube
from explainer.errors import EVError
from explainer.video import load_video
from test_ev_timeline import script_of, video

FPS = 30
DAY1, DAY2 = dt.date(2026, 12, 8), dt.date(2026, 12, 9)


def configure(v, **cfg):
    """Update video.yaml and load the video again."""
    data = yaml.safe_load((v.dir / "video.yaml").read_text(encoding="utf-8"))
    data.update(cfg)
    (v.dir / "video.yaml").write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    from explainer.workspace import load_workspace
    return load_video(load_workspace(v.dir.parent.parent), v.slug)


def timeline(v, lang=None):
    data = {"lang": lang or v.primary, "fps": FPS, "total": 30, "scenes": [
        {"id": 1, "title": "Blue", "start": 0, "dur": 30, "audio": "narration/scene-01.take-1.mp3", "paras": [],
         "words": []}]}
    v.timeline_path(lang).write_text(json.dumps(data), encoding="utf-8")


def ready(ev_ws, languages=("en",), voice=None, **cfg):
    v = video(ev_ws, script_of(("Blue", ["The sky is blue."])), languages=languages)
    v = configure(v, voice=voice or {"id": "v-sarah", "name": "Sarah - Mature, Reassuring", "speed": 1.0}, **cfg)
    for code in v.languages:
        timeline(v, code if code != v.primary else None)
    return v


@pytest.fixture
def day(monkeypatch):
    """Set the local date the films are rendered on."""
    state = {"day": DAY1}
    monkeypatch.setattr(films, "today", lambda: state["day"])
    return state


@pytest.fixture
def engine(monkeypatch):
    """A render that writes its raw file and a loudness pass that writes the film; returns the films written."""
    from contextlib import contextmanager

    @contextmanager
    def session(video, lang):
        yield video.work, None, {}
    monkeypatch.setattr(finish, "engine_session", session)
    monkeypatch.setattr(finish.engine, "tool", lambda rt, name: ["tool"])

    def run_node(cmd, cwd, env):
        open(cmd[cmd.index("--out") + 1], "wb").write(b"raw")
        return 0
    monkeypatch.setattr(finish.engine, "run_node", run_node)
    written = []

    def loudnorm(src, dst, target):
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(f"film from {src.name}".encode())
        written.append(dst)
    monkeypatch.setattr(finish, "loudnorm", loudnorm)
    return written


# ---- the folder's name ----------------------------------------------------------------------------------------------

def test_folder_name_is_date_language_voice_and_the_optional_tag(ev_ws):
    v = ready(ev_ws, ("en", "pt-BR"), films={"pt-BR": {"voice": "Lucas", "tag": "casual"}})
    assert films.folder_name(v, "en", DAY1) == "2026-12-08_en_Sarah"        # the voice's own name, no description
    assert films.folder_name(v, "pt-BR", DAY1) == "2026-12-08_pt-BR_Lucas_casual"


@pytest.mark.parametrize("raw,clean", [
    ("Ana Lúcia", "Ana-Lúcia"), ("dry_take", "dry-take"), ("../x/y", "xy"), ("  A  b ", "A-b"), ("Dr. Who", "Dr-Who"),
    ("--", ""), ("Zoë", "Zoë"),
])
def test_voice_and_tag_are_cleaned_for_a_folder_name(raw, clean):
    assert films.clean(raw) == clean


def test_a_voice_without_a_name_falls_back_to_its_id_then_to_voice(ev_ws):
    v = ready(ev_ws, voice={"id": "abc123", "name": ""})
    assert films.folder_name(v, "en", DAY1) == "2026-12-08_en_abc123"
    v = configure(v, voice={"id": "", "name": ""})
    assert films.folder_name(v, "en", DAY1) == "2026-12-08_en_voice"


def test_films_must_map_languages_to_settings(ev_ws):
    v = ready(ev_ws, films=["casual"])
    with pytest.raises(EVError, match=r"`films:` maps a language"):
        films.folder_name(v, "en", DAY1)


# ---- rendering into the folder ----------------------------------------------------------------------------------------

def test_final_goes_to_todays_folder_with_the_same_names_every_time(ev_ws, day, engine):
    v = ready(ev_ws, ("en", "pt-BR"), films={"pt-BR": {"voice": "Lucas", "tag": "casual"}})
    assert finish.render(v, "final", None, None) == v.results / "2026-12-08_en_Sarah" / "video.mp4"
    assert finish.render(v, "final", "pt-BR", None) == v.results / "2026-12-08_pt-BR_Lucas_casual" / "video.mp4"
    assert finish.render(v, "rough", None, None) == v.results / "sky.rough.mp4"  # a rough cut is not a finished film


def test_same_day_render_is_refused_over_the_film_unless_as_or_replace(ev_ws, day, engine):
    v = ready(ev_ws)
    first = finish.render(v, "final", None, None)
    with pytest.raises(EVError, match=r"video\.mp4 is already published.*--as <new name>.*--replace"):
        finish.render(v, "final", None, None)
    assert first.read_bytes() == b"film from final-raw.2026-12-08_en_Sarah.video.mp4"
    assert finish.render(v, "final", None, "round-2") == first.parent / "round-2.mp4"
    assert finish.render(v, "final", None, None, replace=True) == first


def test_a_later_day_gets_a_new_folder_and_leaves_the_earlier_one_alone(ev_ws, day, engine):
    v = ready(ev_ws)
    first = finish.render(v, "final", None, None)
    first.write_bytes(b"approved")
    day["day"] = DAY2
    second = finish.render(v, "final", None, None)
    assert second == v.results / "2026-12-09_en_Sarah" / "video.mp4"
    assert first.read_bytes() == b"approved"
    assert films.find(v, "en").dir == second.parent


def test_as_names_cannot_leave_the_folder(ev_ws, day, engine):
    v = ready(ev_ws)
    for bad in ("../x", "a/b", ".hidden", "a\\b", ""):
        with pytest.raises(EVError, match="--as"):
            finish.render(v, "final", None, bad)
    assert engine == []


@pytest.mark.parametrize("name,published", [("video", "video.mp4"), ("video.music", "video.music.mp4")])
def test_the_guard_compares_where_the_file_lands(ev_ws, day, engine, name, published):
    v = ready(ev_ws)
    folder = v.results / "2026-12-08_en_Sarah"
    folder.mkdir(parents=True)
    (folder / published).write_bytes(b"published")
    with pytest.raises(EVError, match=rf"{published.replace('.', '[.]')} is already published"):
        finish.render(v, "final", None, name)
    assert (folder / published).read_bytes() == b"published"


def test_a_failed_render_leaves_no_empty_folder(ev_ws, day, engine, monkeypatch):
    v = ready(ev_ws)

    def fails(src, dst, target):
        raise EVError("the loudness pass failed: disk full")
    monkeypatch.setattr(finish, "loudnorm", fails)
    with pytest.raises(EVError, match="disk full"):
        finish.render(v, "final", None, None)
    assert not (v.results / "2026-12-08_en_Sarah").exists()


def test_takes_in_another_voice_need_the_languages_own_voice_name(ev_ws, day, engine):
    v = ready(ev_ws, ("en", "pt-BR"))
    take = v.takes_dir("pt-BR") / "scene-01.take-1.json"
    take.parent.mkdir(parents=True, exist_ok=True)
    take.write_text(json.dumps({"voice": "v-lucas"}), encoding="utf-8")
    timeline_pt = json.loads(v.timeline_path("pt-BR").read_text(encoding="utf-8"))
    timeline_pt["scenes"][0]["audio"] = "narration/pt-BR/scene-01.take-1.mp3"
    v.timeline_path("pt-BR").write_text(json.dumps(timeline_pt), encoding="utf-8")
    with pytest.raises(EVError, match=r"another voice.*films:.*pt-BR.*voice"):
        finish.render(v, "final", "pt-BR", None)
    assert engine == []
    v = configure(v, films={"pt-BR": {"voice": "Lucas"}})
    assert finish.render(v, "final", "pt-BR", None).parent.name == "2026-12-08_pt-BR_Lucas"
    v = configure(v, films={}, voice={"id": "", "name": ""})  # no voice named at all: nothing to contradict
    assert finish.render(v, "final", "pt-BR", None).parent.name == "2026-12-08_pt-BR_voice"


# ---- finding the film later -------------------------------------------------------------------------------------------

def test_audio_music_and_sheets_use_the_newest_folder_holding_that_film(ev_ws, day, engine, monkeypatch, tmp_path):
    v = ready(ev_ws)
    a = finish.render(v, "final", None, None)
    day["day"] = DAY2
    b = finish.render(v, "final", None, "round-2")  # day 2 has only the round
    assert films.find(v, "en").dir == a.parent       # the film to upload is still day 1's
    assert films.find(v, "en", "round-2").dir == b.parent
    finish.render(v, "audio", None, None, replace=True)
    assert engine[-1] == a
    monkeypatch.setattr(finish, "_duration", lambda f: 60.0)
    monkeypatch.setattr(finish, "_bed_start", lambda bed: 0.0)
    runs = []
    monkeypatch.setattr(finish, "_run", lambda cmd, what: runs.append(cmd[-1]) or open(cmd[-1], "wb").write(b"m"))
    monkeypatch.setattr(finish.shutil, "which", lambda n: "/x/" + n)
    bed = tmp_path / "bed.mp3"
    bed.write_bytes(b"bed")
    assert finish.music(v, bed, None, "round-2") == b.parent / "round-2.music.mp4"
    assert finish.music(v, bed, None, None) == a.parent / "video.music.mp4"
    with pytest.raises(EVError, match="already published"):
        finish.music(v, bed, None, None)


def test_find_names_the_other_folders_when_voice_or_tag_differ(ev_ws, day, engine):
    v = ready(ev_ws)
    finish.render(v, "final", None, None)
    v = configure(v, films={"en": {"tag": "short"}})
    with pytest.raises(EVError, match=r"no video\.mp4 for en.*render sky final.*2026-12-08_en_Sarah"):
        films.find(v, "en")


def test_audio_needs_an_earlier_final_of_that_name(ev_ws, day, engine):
    v = ready(ev_ws)
    finish.render(v, "final", None, "round-2")
    with pytest.raises(EVError, match="final"):
        finish.render(v, "audio", None, None)
    assert finish.render(v, "audio", None, "round-2").name == "round-2.mp4"


# ---- the flat layout of 0.1.x ---------------------------------------------------------------------------------------------

def flat(v, *names):
    v.results.mkdir(parents=True, exist_ok=True)
    for n in names:
        f = v.results / n
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"old " + n.encode())


def test_a_flat_video_keeps_working(ev_ws, day, engine, monkeypatch, tmp_path):
    v = ready(ev_ws, ("en", "pt-BR"))
    flat(v, "sky.mp4", "sky.pt-BR.mp4")
    assert films.find(v, "en").flat and films.find(v, "en").film() == v.results / "sky.mp4"
    assert films.find(v, "pt-BR").film() == v.results / "sky.pt-BR.mp4"
    out = youtube.write_captions(v, "pt-BR")
    assert [p.relative_to(v.results).as_posix() for p in out] == ["youtube/captions.pt-BR.srt", "youtube/captions.pt-BR.vtt"]
    monkeypatch.setattr(finish, "_duration", lambda f: 60.0)
    monkeypatch.setattr(finish, "_bed_start", lambda bed: 0.0)
    monkeypatch.setattr(finish, "_run", lambda cmd, what: open(cmd[-1], "wb").write(b"m"))
    monkeypatch.setattr(finish.shutil, "which", lambda n: "/x/" + n)
    bed = tmp_path / "bed.mp3"
    bed.write_bytes(b"bed")
    assert finish.music(v, bed, None, None) == v.results / "sky.music.mp4"
    with pytest.raises(EVError, match=r"sky\.music\.mp4 is already published"):
        finish.music(v, bed, None, None)
    (v.work).mkdir(parents=True, exist_ok=True)
    (v.work / "final-raw.sky.mp4").write_bytes(b"raw")  # 0.1.x's raw render of sky.mp4
    with pytest.raises(EVError, match=r"sky\.mp4 is already published"):
        finish.render(v, "audio", None, None)
    assert finish.render(v, "audio", None, None, replace=True) == v.results / "sky.mp4"
    # a new final goes to its folder and leaves the flat film alone
    assert finish.render(v, "final", None, None).parent.name == "2026-12-08_en_Sarah"
    assert (v.results / "sky.mp4").exists()
    assert films.find(v, "en").dir.name == "2026-12-08_en_Sarah"


def test_published_lists_both_layouts(ev_ws, day, engine):
    v = ready(ev_ws, ("en", "pt-BR"))
    finish.render(v, "final", "pt-BR", None)
    got = {p.relative_to(v.results.resolve()).as_posix() for p in films.published(v)}
    assert {"sky.mp4", "sky.music.mp4", "sky.pt-BR.mp4", "sky.pt-BR.music.mp4", "2026-12-08_pt-BR_Sarah/video.mp4",
            "2026-12-08_pt-BR_Sarah/video.music.mp4"} == got


# ---- tidy ----------------------------------------------------------------------------------------------------------------

def test_tidy_moves_a_flat_folder_into_film_folders_and_never_overwrites(ev_ws, day):
    v = ready(ev_ws, ("en", "pt-BR"), films={"pt-BR": {"voice": "Lucas"}})
    flat(v, "sky.mp4", "sky.music.mp4", "sky.v2.mp4", "sky-round-3.mp4", "sky.pt-BR.mp4", "sky.rough.mp4",
         "youtube/captions.srt", "youtube/captions.vtt", "youtube/description.txt", "youtube/pinned.txt",
         "youtube/captions.pt-BR.srt", "youtube/description.pt-BR.txt", "youtube/thumb-moon.jpg",
         "youtube/thumb-moon.320.jpg", "youtube/thumb-moon.168.jpg", "youtube/thumb-alpha.jpg",
         "youtube/thumb-alpha.pt-BR.jpg", "youtube/earlier-thumbs/thumb-old.jpg", "youtube/index.html")
    en_day = dt.datetime(2026, 11, 2, 12).timestamp()
    os.utime(v.results / "sky.mp4", (en_day, en_day))
    pt_day = dt.datetime(2026, 11, 20, 12).timestamp()
    os.utime(v.results / "sky.pt-BR.mp4", (pt_day, pt_day))
    before = sorted(p.relative_to(v.results).as_posix() for p in v.results.rglob("*"))

    plan, kept = films.tidy(v, apply=False)
    assert sorted(p.relative_to(v.results).as_posix() for p in v.results.rglob("*")) == before  # a dry run moves nothing
    en, pt = "2026-11-02_en_Sarah", "2026-11-20_pt-BR_Lucas"
    moves = {a.relative_to(v.results).as_posix(): b.relative_to(v.results).as_posix() for a, b in plan}
    assert moves == {
        "sky.mp4": f"{en}/video.mp4", "sky.music.mp4": f"{en}/video.music.mp4", "sky.v2.mp4": f"{en}/video.v2.mp4",
        "sky-round-3.mp4": f"{en}/sky-round-3.mp4", "youtube/captions.srt": f"{en}/captions.srt",
        "youtube/captions.vtt": f"{en}/captions.vtt", "youtube/description.txt": f"{en}/description.txt",
        "youtube/pinned.txt": f"{en}/pinned-comment.txt",
        "youtube/thumb-alpha.jpg": f"{en}/thumbnail.jpg", "youtube/thumb-moon.jpg": f"{en}/thumbnail-b.jpg",
        "youtube/thumb-moon.320.jpg": f"{en}/youtube/thumbnail-b.320.jpg",
        "youtube/thumb-moon.168.jpg": f"{en}/youtube/thumbnail-b.168.jpg",
        "youtube/earlier-thumbs/thumb-old.jpg": f"{en}/youtube/earlier-thumbs/thumb-old.jpg",
        "sky.pt-BR.mp4": f"{pt}/video.mp4", "youtube/captions.pt-BR.srt": f"{pt}/captions.srt",
        "youtube/description.pt-BR.txt": f"{pt}/description.txt", "youtube/thumb-alpha.pt-BR.jpg": f"{pt}/thumbnail.jpg",
    }
    assert kept == []

    (v.results / en).mkdir()
    (v.results / en / "captions.srt").write_bytes(b"already here")
    plan, kept = films.tidy(v, apply=True)
    assert (v.results / en / "captions.srt").read_bytes() == b"already here"          # never overwritten
    assert (v.results / "youtube" / "captions.srt").read_bytes() == b"old youtube/captions.srt"
    assert [k.relative_to(v.results).as_posix() for k, _why in kept] == ["youtube/captions.srt"]
    assert (v.results / en / "video.mp4").read_bytes() == b"old sky.mp4"
    assert (v.results / pt / "video.mp4").read_bytes() == b"old sky.pt-BR.mp4"
    assert (v.results / "sky.rough.mp4").exists() and (v.results / "youtube" / "index.html").exists()
    log = (v.results / "MOVES.md").read_text(encoding="utf-8")
    assert "sky.pt-BR.mp4" in log and f"{pt}/video.mp4" in log and "youtube/captions.srt" in log and "kept" in log
    keys = (v.results / en / "youtube" / films.KEYS_FILE).read_text(encoding="utf-8")
    assert "thumbnail.jpg\talpha" in keys and "thumbnail-b.jpg\tmoon" in keys
    assert films.find(v, "en").dir.name == en and films.find(v, "pt-BR").dir.name == pt
    assert films.tidy(v, apply=True)[0] == []  # nothing left to move


def test_cli_tidy_is_a_dry_run_unless_apply(ev_ws, day, monkeypatch, capsys):
    monkeypatch.setenv("EXPLAINER_VIDEOS_HOME", str(ev_ws.root))
    v = ready(ev_ws)
    flat(v, "sky.mp4")
    assert cli.main(["tidy", "sky"]) == 0
    out = capsys.readouterr().out
    assert "sky.mp4" in out and "video.mp4" in out and "--apply" in out and (v.results / "sky.mp4").exists()
    assert cli.main(["tidy", "sky", "--apply"]) == 0
    assert not (v.results / "sky.mp4").exists() and list(v.results.glob("*/video.mp4"))


# ---- the other commands ---------------------------------------------------------------------------------------------------

def test_notes_page_finds_the_newest_film_in_any_folder_of_the_language(ev_ws, day, engine):
    v = ready(ev_ws, ("en", "pt-BR"))
    flat(v, "sky.mp4", "sky.rough.mp4")
    os.utime(v.results / "sky.mp4", (1000, 1000))
    os.utime(v.results / "sky.rough.mp4", (2000, 2000))
    pt = finish.render(v, "final", "pt-BR", None)
    os.utime(pt, (9000, 9000))
    assert notes.pick_film(v, None, None).name == "sky.rough.mp4"
    en = finish.render(v, "final", None, None)
    (en.parent / "video.part.mp4").write_bytes(b"x")
    assert notes.pick_film(v, None, None) == en
    assert notes.pick_film(v, "pt-BR", None) == pt
    assert films.key(v, en) == "2026-12-08_en_Sarah.video" and films.key(v, v.results / "sky.mp4") == "sky"


def test_where_prints_the_newest_film_folder_per_language(ev_ws, day, engine, monkeypatch, capsys):
    monkeypatch.setenv("EXPLAINER_VIDEOS_HOME", str(ev_ws.root))
    v = ready(ev_ws, ("en", "pt-BR"))
    finish.render(v, "final", None, None)
    assert cli.main(["where", "sky"]) == 0
    out = capsys.readouterr().out
    assert f"film en: {v.results / '2026-12-08_en_Sarah'}" in out and "film pt-BR: none yet" in out


def test_measure_and_transcribe_film_take_the_video_name(ev_ws, day, engine, monkeypatch, capsys):
    monkeypatch.setenv("EXPLAINER_VIDEOS_HOME", str(ev_ws.root))
    v = ready(ev_ws)
    film = finish.render(v, "final", None, None)
    seen = []
    monkeypatch.setattr(finish, "measure", lambda f: seen.append(f) or (-14.0, -1.6))
    monkeypatch.setattr(finish, "_duration", lambda f: 61.0)
    assert cli.main(["measure", "sky"]) == 0
    assert seen == [film]
    assert cli.main(["measure", str(film)]) == 0 and seen[-1] == film
    from explainer import transcribe
    heard = []
    monkeypatch.setattr(transcribe, "transcribe_film", lambda video, mp4, lang: heard.append(mp4) or ["ok"])
    assert cli.main(["transcribe-film", "sky"]) == 0
    assert heard == [film]
